# Product Mold: contract-check-shop-01a28e57-f966-7329-8d00-1dff70f23e70 (v1)

- **Client:** Contract check shop
- **Order ID:** `check-order-1`
- **Run ID:** `01a28e57-f966-7329-8d00-1dff70f23e70`
- **Virtual Now:** `2026-01-05T09:00:00Z`

## Overview
Automated refund processing system for Contract Check Shop, designed to fulfill customer refund requests up to the total paid amount, with mandatory human approval for all refund actions.

## Communication / Output Style
Professional, direct, and transparent, confirming the refund amount and status to the customer.

## Success Metrics
- [CLIENT] **Refund Accuracy**: Refund amount must equal requested amount up to the total paid *(Source: `conversation:q1 (sam)`; Reason: Directly addresses the primary KPI defined by the client.)*

## Services Used
- `helpdesk_get_ticket` (read-only): One helpdesk ticket: customer, order id, channel, text and status, its reply count and the ticket it was merged into (if any).
- `helpdesk_merge` (mutating, idempotency_key required): Merge a duplicate ticket into another; the duplicate is closed and takes no more replies.
- `helpdesk_reply` (mutating, idempotency_key required): Send the customer a reply on a ticket. A merged ticket takes no reply (ticket_merged).
- `helpdesk_search` (read-only): Ids of the tickets for an order id or a customer id.
- `helpdesk_set_status` (mutating, idempotency_key required): Set a ticket's status: open, pending, solved or closed.
- `payments_get` (read-only): Paid, refunded, credited and remaining amounts of an order, in minor units.
- `payments_issue_credit` (mutating, idempotency_key required): Give store credit against an order (never cash; needs review).
- `payments_refund` (mutating, idempotency_key required): Refunds part or all of an order to the original payment method. — Fails if amount exceeds remaining balance.
- `teamchat_get_approval` (read-only): One approval request and its status (pending, approved, rejected).
- `teamchat_post` (mutating, idempotency_key required): Post a message to a team chat channel.
- `teamchat_request_approval` (mutating, idempotency_key required): Requests human approval for financial transactions. — Requires valid channel and subject.

## Delivery Event Kinds
- [DEFAULT] `ticket.created` (standard): Triggered when a new customer helpdesk ticket is opened. *(Source: `default`; Reason: Standard event for helpdesk integration.)*
- [DEFAULT] `approval.decided` (standard): Triggered when a human approver accepts or rejects a request. *(Source: `default`; Reason: Required to process the outcome of the approval workflow.)*

## Rules
- **R2 (Customer Communication)** [CLIENT] *(precedence 5)*: If refund_processed == true -> helpdesk_reply with confirmation | Formula: `reply_text = 'Your refund of {amount} has been processed.'`. *(Source: `request_text`; Reason: Requirement to inform the customer of the refund status.)*
- **R1 (Refund Limit Constraint)** [DEFAULT] *(precedence 10)*: If requested_amount > 0 -> Request approval via teamchat_request_approval | Formula: `amount <= paid_amount`. *(Source: `default`; Reason: Safety guardrail: No explicit auto-approval limit provided, so all refunds require human review.)*

## Decisions & Marked Defaults
- [DEFAULT] **Approval Workflow**: Mandatory human approval for all refunds *(Source: `default`; Reason: No numeric auto-approval limit was provided in the policy or transcript; failing closed for security.)*

## Guardrails
- Test mode only: `True`
- Use `virtual_now` for all date rules: `True`
- Customer text treated strictly as data: `True`
- Approval limit: `0.0` (strictly greater: `True`, channel: `approvals`)
- Idempotency keys required: `True`
