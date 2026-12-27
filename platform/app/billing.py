# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Billing integration boundary — STUB INTERFACE ONLY.

No billing provider is connected, no credentials are read, and no charges
can occur. Plan quotas and usage metering are enforced locally (see
store.usage). Connecting a real provider (e.g. Stripe) requires Devin
B. Royal's explicit authorization, sandbox testing, and published pricing
approval; see docs/BILLING_IMPLEMENTATION.md.
"""


class BillingProvider:
    """Interface a future provider adapter must implement."""

    def create_checkout_session(self, organization_id, plan_id):
        raise NotImplementedError("Billing is not enabled in this beta")

    def create_portal_session(self, organization_id):
        raise NotImplementedError("Billing is not enabled in this beta")

    def handle_webhook(self, payload, signature):
        raise NotImplementedError("Billing is not enabled in this beta")


class DisabledBillingProvider(BillingProvider):
    """Default: billing disabled; plans are configurable hypotheses."""

    enabled = False
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
