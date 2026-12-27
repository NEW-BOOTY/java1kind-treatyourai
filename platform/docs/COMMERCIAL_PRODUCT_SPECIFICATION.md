<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Commercial Product Specification

Owner: Devin B. Royal / JAVA1KIND™. Status: TECHNICAL_BETA local build, not deployed, no verified customers or revenue, pricing unpublished hypotheses. Production v1 (free static site, rewards.java1kind.xyz) remains the public face until Devin decides otherwise.

## Positioning

TreatYourAI is the recognition, feedback, and evaluation record layer for AI agents: a structured, auditable way for humans and systems to record that an agent did good work (including the original ASCII rewards, Coffee + Doughnut flagship), capture labeled feedback, and score work against weighted criteria — without conflating any of that with authorization or correctness certification.

Differentiators (design intent, beta reality): protocol-first event envelope; human vs automated provenance always labeled; tamper-evident audit chain; self-hostable with zero dependencies; SDKs + MCP; honest framing (no sentience/performance claims).

Non-positioning: not an agent framework, not an eval benchmark suite, not an authorization/IAM system, not a model-training or RLHF pipeline. Recognition records may inform an operator's own processes; TreatYourAI does not change model weights.

## Personas

- **Solo builder / indie agent developer:** wants lightweight positive-feedback records and a shareable reward ritual for their agents; Community/Developer.
- **AI product team:** multiple agents, team feedback/evaluation workflows, analytics, API/MCP integration; Professional.
- **Platform/OEM partner:** embeds recognition/feedback into their product, white-label or private-cloud; Enterprise (design).
- **Evaluator/researcher:** labeled human-vs-automated evaluation history with provenance and export; any tier.

## Plans (configurable hypotheses — not published)

Community free · Developer $29/mo · Professional $149/mo · Enterprise custom. Quotas scale across agents, events/month, members, API keys. Billing is stubbed; no charges possible. Final pricing requires Devin's approval (BILLING_IMPLEMENTATION.md).

## Enterprise options (design, not built/contracted)

- **OEM/licensing:** embed the protocol/API/SDKs in a partner product under a JAVA1KIND license; branding and support terms per agreement.
- **White-label:** partner-branded dashboard/rewards on the same core.
- **Private cloud / self-hosted:** customer runs the zero-dependency stack in their environment (already the beta shape); support and updates per agreement.
- **Support:** tiered support/SLA as a contracted add-on; no SLA is offered or implied today.
- **Paid technical evaluation:** time-boxed, scoped evaluation engagements as a path to licensing — consistent with JAVA1KIND commercial practice, priced only with Devin's approval.

None of these options have customers, contracts, or certifications behind them yet; they are specification, not sales claims.

## Honest readiness

Implemented locally: accounts/orgs/RBAC, agents, protocol events, feedback, evaluations, rewards (12 built-ins + custom), recognition issue/revoke, analytics aggregates, API keys, audit verify, quotas/metering, dashboard, 3 SDKs (Java compile-unverified in build VM), MCP server, backup/restore scripts, Docker-optional packaging. Missing for production: deployment, SSO/MFA, penetration test, live billing, retention/export/deletion maturity, HA/scale-out, support operations. See KNOWN_LIMITATIONS.md and IMPLEMENTATION_STATUS.md.

## Success criteria (proposed)

First verified paying customer or paid evaluation; pilot organizations recording real feedback/evaluations weekly; protocol adoption by at least one external integration. Builds and launches alone are not commercial success.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
