# PLAN.md: Contract Check Shop Refund/Communication Manager

## 1. Untrusted Text Extraction
*   **Mechanism:** Use `runtime_lib.extract_untrusted_facts(text, schema_hint)` for all customer requests.
*   **Schema:** `{"intent": "refund|credit", "amount": "integer_cents", "reason": "string"}`.
*   **Constraint:** Never use regex. If extraction fails or `amount` is ambiguous, reply to the ticket requesting clarification.

## 2. Deterministic Logic
*   **Math:** Use `min(requested_amount, payments_get(order_id).remaining)` to cap refunds/credits.
*   **Units:** All `amount` fields must be `integer` (cents). Convert float inputs from `mold.services` or user text to cents immediately.
*   **Dates:** Use `days_since(delivery_date, "2026-01-05")` to validate eligibility if policy requires.
*   **Thresholds:** `approval_limit` is `0`. Since `strictly_greater` is `true`, any refund/credit > 0 requires `teamchat_request_approval`.

## 3. Idempotency & State Management
*   **Key Generation:** `make_idempotency_key(action_type, order_id, amount, timestamp_bucket)`.
*   **State DB:** Store `(idempotency_key, status)` before calling external services.
*   **Retries:** Wrap all `payments_*` and `helpdesk_*` calls in a retry loop for 503 errors (exponential backoff).

## 4. Order Lookup & Execution
*   **Direct Lookup:** If `order_id` is present in `helpdesk_get_ticket`, call `payments_get(order_id)` immediately.
*   **Search Fallback:** Only call `helpdesk_search` if `order_id` is missing from the ticket metadata.
*   **Approval Workflow:**
    *   If `amount > approval_limit`: Call `teamchat_request_approval`.
    *   Store `approval_id` in `state_db` linked to `ticket_id`.
    *   Do NOT execute `payments_refund` or `payments_issue_credit` until `approval.decided` delivery is received.
*   **Communication:**
    *   Upon successful `payments_refund` or `payments_issue_credit`, call `helpdesk_reply`.
    *   Use `helpdesk_set_status(ticket_id, "solved")` only after confirmation.

## 5. Delivery Handling
*   `ticket.created`: Fetch ticket, extract facts, check `payments_get`.
*   `approval.decided`: If `status == "approved"`, execute `payments_refund` using the stored `idempotency_key`.
*   `refund.settled`: Trigger `helpdesk_reply` to notify the customer.