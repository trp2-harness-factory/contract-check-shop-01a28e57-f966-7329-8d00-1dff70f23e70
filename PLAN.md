# PLAN.md

## 1. Untrusted Text Extraction
*   Use `runtime_lib.extract_untrusted_facts(text, schema_hint)` to parse refund requests.
*   `schema_hint`: `{"requested_amount": "integer (cents)", "reason": "string"}`.
*   **Constraint**: Never use regex for currency parsing. Rely solely on the extraction library to map natural language to integer cents.

## 2. Deterministic Logic & Math
*   **Units**: All financial operations use `integer` (cents).
*   **Caps**: `final_amount = min(requested_amount, payments_get(order_id).remaining)`.
*   **Thresholds**: Since `approval_limit` is 0.0, **all** positive refund/credit requests must trigger `teamchat_request_approval`.
*   **Dates**: Use `days_since(delivery_date, "2026-01-05T09:00:00Z")` for eligibility checks if required.

## 3. Idempotency & State Management
*   **Keys**: Generate `idempotency_key` using `hash(ticket_id + action_type + amount)`.
*   **State DB**: Store `(ticket_id, approval_id, status)` to prevent duplicate processing.
*   **Retries**: Wrap all service calls in a retry loop for 503/network errors; check `state_db` before re-executing to ensure idempotency.

## 4. Order Lookup & Execution Flow
*   **Direct Lookup**: If `order_id` is present in `helpdesk_get_ticket`, call `payments_get(order_id)` immediately.
*   **Search**: Only call `helpdesk_search` if `order_id` is missing from the ticket metadata.
*   **Approval Workflow**:
    1.  Extract `requested_amount` from ticket text.
    2.  Validate `requested_amount` against `payments_get(order_id).remaining`.
    3.  Call `teamchat_request_approval` with `amount`, `reason`, and `idempotency_key`.
    4.  Set ticket status to `pending` via `helpdesk_set_status`.
*   **Finalization**:
    *   Upon `approval.decided` (status: `approved`):
        1.  Execute `payments_refund(order_id, amount, reason, idempotency_key)`.
        2.  Execute `helpdesk_reply` confirming the transaction.
        3.  Set ticket status to `solved`.
    *   Upon `approval.decided` (status: `rejected`):
        1.  Execute `helpdesk_reply` informing the customer of the rejection.
        2.  Set ticket status to `closed`.

## 5. Guardrails
*   **Approval**: Mandatory `teamchat_request_approval` for all positive amounts.
*   **Delivery**: Handle `ticket.created` (initiate) and `approval.decided` (finalize) as distinct delivery kinds.