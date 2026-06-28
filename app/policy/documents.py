"""
Seed policy documents — placeholder company SOPs for the Policy RAG tool.

These are plausible DEFAULTS so the policy retrieval path works before real
documents exist. Replace the contents (or point the embed script at real files)
when actual policy documents are available, then re-run data/embed_policies.py.

Each document is a dict: {id, title, text}.
"""

SEED_POLICIES: list[dict] = [
    {
        "id": "refund_sop",
        "title": "Refund Standard Operating Procedure",
        "text": (
            "Refunds are issued when an order is confirmed lost, damaged on arrival, "
            "or returned to sender due to a fault on the courier's side. For prepaid "
            "orders, refund the full declared value to the original payment method "
            "within 5 business days. For Cash-on-Delivery (COD) orders that were never "
            "collected, no charge was made, so no monetary refund applies; instead, "
            "offer a re-delivery or order cancellation. Partial refunds (up to 50%) may "
            "be offered as a goodwill gesture when a delivery is late beyond the SLA but "
            "still completed. All refunds above the declared value require supervisor "
            "approval."
        ),
    },
    {
        "id": "cod_handling_sop",
        "title": "Cash-on-Delivery Handling SOP",
        "text": (
            "For COD orders, the rider must collect the exact cod_amount at the point of "
            "delivery. If the customer cannot pay, the rider records a failed delivery "
            "with reason 'payment not available' and a re-attempt is scheduled. After "
            "three failed COD attempts, the order is returned to sender and the case is "
            "escalated to the COD recovery team. COD amounts collected must be reconciled "
            "the same day. A COD collection rate below 90% for a rider triggers a review."
        ),
    },
    {
        "id": "delivery_sla",
        "title": "Delivery Service-Level Agreement",
        "text": (
            "Standard deliveries must be completed within 3 business days of order "
            "creation. A delivery is 'on time' if marked delivered within that window. "
            "A delivery exceeding the window is an SLA breach and must be flagged. Each "
            "order is allowed up to three delivery attempts before being returned to "
            "sender. Customers should be proactively notified after the first failed "
            "attempt. Routes with an SLA breach rate above 20% are escalated for review."
        ),
    },
    {
        "id": "escalation_rules",
        "title": "Incident Escalation Rules",
        "text": (
            "Escalate to a supervisor when: an order has three or more failed delivery "
            "attempts; a COD amount over 5000 was not collected; a customer has filed "
            "more than two complaints in 30 days (repeat complainant); or a package is "
            "reported damaged or lost. High-value orders (declared value over 10000) are "
            "escalated automatically on any incident. Escalations must be acknowledged "
            "within 4 hours."
        ),
    },
    {
        "id": "returns_policy",
        "title": "Returns and Re-delivery Policy",
        "text": (
            "An order is returned to sender after three failed delivery attempts, on "
            "customer request, or when the delivery address is invalid. A returned order "
            "may be re-dispatched once the address is corrected, at no extra charge to "
            "the customer if the fault was on the courier's side. Returned COD orders "
            "incur no charge. Items returned damaged must be photographed and logged as "
            "an incident before processing any compensation."
        ),
    },
]
