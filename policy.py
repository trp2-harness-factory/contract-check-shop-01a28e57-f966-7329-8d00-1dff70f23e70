from typing import Any
from runtime_lib import (
    AppStateDB, WorldToolClient, days_since, parse_virtual_date, 
    round_money, make_idempotency_key, frame_untrusted_text, 
    extract_untrusted_facts
)

def handle_delivery(*, request_id: str, kind: str, virtual_now: str, payload: dict[str, Any], mold: dict[str, Any], state_db: AppStateDB, world: WorldToolClient | None) -> tuple[str, str]:
    if world is None: return ('handled', 'No world client')
    
    approval_channel = str((mold.get('guardrails') or {}).get('approval_channel') or 'approvals').lstrip('#')

    if kind == 'ticket.created':
        tid = str(payload.get('ticket_id') or '')
        if state_db.get_event_result(f'ticket:{tid}'): return ('handled', 'Already processed')
        
        t = world.call('helpdesk_get_ticket', {'ticket_id': tid})
        nt = t.get('ticket') if isinstance(t.get('ticket'), dict) else {}
        text = t.get('text') or t.get('message') or nt.get('text') or nt.get('message') or ''
        order_id = payload.get('order_id') or t.get('order_id') or nt.get('order_id') or ''
        
        facts = extract_untrusted_facts(text, {'intent': 'refund', 'amount_cents': 0})
        req_amt = int(facts.get('amount_cents') or 0)
        
        if not order_id:
            return ('handled', 'No order ID found')
            
        order = world.call('payments_get', {'order_id': order_id})
        remaining = order.get('remaining', 0)
        amount = min(req_amt, remaining) if req_amt > 0 else remaining
        
        if amount <= 0:
            world.call('helpdesk_reply', {'ticket_id': tid, 'text': 'No refundable amount found.', 'idempotency_key': make_idempotency_key(tid, 'reply_zero')})
            return ('handled', 'Zero amount')

        # Approval flow
        resp = world.call('teamchat_request_approval', {
            'channel': approval_channel,
            'subject': f'Refund request for {order_id}',
            'amount': amount,
            'reason': f'Customer requested refund for ticket {tid}'
        }, idempotency_key=make_idempotency_key(tid, 'teamchat_request_approval'))
        
        aid = str(resp.get('approval_id') or '')
        state_db.save_pending_approval(aid, tid, {'order_id': order_id, 'amount': amount, 'ticket_id': tid})
        world.call('teamchat_post', {'channel': approval_channel, 'text': f'Refund request for order {order_id} of {amount} pending.', 'idempotency_key': make_idempotency_key(tid, 'post_approval')})
        state_db.save_event_result(f'ticket:{tid}', {'status': 'deferred', 'summary': 'Pending approval'})
        return ('deferred', f'Approval {aid} requested')

    if kind == 'approval.decided':
        aid = str(payload.get('approval_id') or '')
        pending = state_db.get_pending_approval(aid)
        if not pending or pending.get('status') != 'pending': return ('handled', 'Already resolved')
        
        pdata = pending.get('payload') or pending
        tid = str(pdata.get('ticket_id') or '')
        order_id = str(pdata.get('order_id') or '')
        amount = int(pdata.get('amount') or 0)
        
        approved = (payload.get('approved') is True) or (str(payload.get('status') or '').lower() == 'approved')
        if approved:
            world.call('payments_refund', {'order_id': order_id, 'amount': amount, 'reason': 'Approved refund', 'idempotency_key': make_idempotency_key(aid, 'refund')})
            world.call('helpdesk_reply', {'ticket_id': tid, 'text': f'Your refund of {amount} has been processed.', 'idempotency_key': make_idempotency_key(tid, 'reply_success')})
            world.call('teamchat_post', {'channel': approval_channel, 'text': f'Refund of {amount} for {order_id} executed.', 'idempotency_key': make_idempotency_key(aid, 'post_success')})
            state_db.mark_approval_resolved(aid, 'resolved')
        else:
            world.call('helpdesk_reply', {'ticket_id': tid, 'text': 'Your refund request was declined.', 'idempotency_key': make_idempotency_key(tid, 'reply_denied')})
            state_db.mark_approval_resolved(aid, 'denied')
        return ('handled', 'Approval decided')

    return ('handled', 'Unknown kind')
