<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Billing Implementation

**Status: metering and quotas implemented; billing provider is a stub; NO live charges are possible; pricing is a configurable hypothesis, not published.** Enabling billing requires Devin B. Royal's explicit approval (provider, prices, terms, tax handling).

## Plans (hypotheses, configurable)

| Plan | Hypothesized price | Intended scope |
|---|---|---|
| Community | Free | Evaluation, small agent counts, core recognition/feedback |
| Developer | $29/mo | Higher quotas, API keys, SDK/MCP use |
| Professional | $149/mo | Teams, higher quotas, analytics, priority support (design) |
| Enterprise | Custom | OEM/white-label/private-cloud/support options (design) |

These numbers exist in configuration so quotas and UI can be exercised locally. They are not an offer, not published pricing, and must not be quoted externally without Devin's approval. Quota values per plan (agents, events/month, members, API keys) are likewise configurable defaults, not commitments.

## Implemented

- Plan definitions in configuration; `GET /v1/plans` exposes them to the dashboard/API.
- Usage metering: `usage_counters` per organization/metric/period; `GET /v1/usage` reports current usage vs quota.
- Quota enforcement: creates/ingestion beyond quota are rejected with structured `429` errors; enforcement is server-side, per tenant.
- Organization `plan` field; plan changes are an admin/owner operation recorded in the audit log.

## Stub interface (not a live integration)

A billing-provider interface abstracts operations such as: create customer, start/cancel subscription, report usage, handle provider webhooks, and reconcile plan state. The shipped implementation is a **stub/no-op provider**: it records intent locally and never calls a payment network, never collects card data, and never charges anyone. No Stripe (or other provider) keys are required or used by this build.

## What Devin must approve before any live billing

1. Provider choice and account (e.g. existing JAVA1KIND Stripe vs new), live vs test keys, and who holds them (secure vault only).
2. Final prices, quotas, trial/refund policy, and published pricing copy.
3. Terms of service, privacy policy, tax/VAT handling, invoicing, dunning, and chargeback process.
4. Webhook security (signature verification), reconciliation jobs, and failure modes (failed payment → grace → downgrade, never silent data deletion).
5. Deployment approval itself (DEPLOYMENT_GUIDE.md gates) — billing on an undeployed beta is meaningless.

## Honest framing

Verified revenue for TreatYourAI is $0 and no customers are claimed. Metering existing in code is engineering progress, not commercial progress.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
