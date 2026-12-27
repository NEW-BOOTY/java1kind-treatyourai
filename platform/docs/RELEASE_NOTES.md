<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Release Notes

## v2.0.0-beta — local platform build (2026-12-27)

First platform build of TreatYourAI. **Local only: not deployed, TECHNICAL_BETA, not production-qualified.** Production v1 (https://rewards.java1kind.xyz, static site + request form) is unchanged and remains the public product.

### Added

- Zero-dependency Python 3.12 backend (`http.server` + `sqlite3`), REST API `/v1`, OpenAPI at `/v1/openapi.json`, `GET /health`.
- Accounts (PBKDF2 passwords, hashed session tokens), organizations, memberships with owner/admin/member/viewer RBAC, tenant isolation via `organization_id`.
- Agent registry with history timeline.
- Protocol v1 event envelope with 10 event types, provenance (human/automated/system), idempotency keys. Schemas/examples under `docs/protocol/`.
- Feedback (record/approve/reject) and evaluations (weighted criteria), both labeled human vs automated.
- Rewards: all 12 v1 built-ins preserved (Coffee + Doughnut flagship) plus organization custom rewards.
- Recognition issue/revoke with retained history. Recognition records a signal only — no privileges, no correctness certification, no model-weight changes.
- Analytics/performance from real stored aggregates only.
- API keys (`tya_` prefix, shown once, hashed at rest, rotate/revoke).
- Hash-chained audit log with `GET /v1/audit/verify` (tamper-evident, not immutable).
- Usage metering and plan quota enforcement; plans are configurable hypotheses (Community free / Developer $29/mo / Professional $149/mo / Enterprise custom), billing provider stubbed, no charges possible.
- Static HTML/JS dashboard served by the backend; no build step.
- SDKs: Python, TypeScript, Java (Java compile-unverified in the build VM).
- MCP stdio server with 7 tools, organization-scoped via API key.
- No-Docker `./start.sh` quickstart (http://127.0.0.1:8765); Docker optional.
- `scripts/backup.sh` / `scripts/restore.sh`.
- Full documentation set under `docs/` (see README index).

### Not included / gated

- No deployment, no public signups, no DNS changes, no v1 migration.
- No live billing, no published pricing, no payment collection.
- No SSO/MFA, no penetration test, no compliance certifications, no HA/scale-out.
- Cloudflare Workers/D1 adapter is a documented path only, not built.

### Test status

Exact test counts for this build: 39 automated tests passed, 0 failed, plus 13-step e2e journey — see TEST_REPORT.md (2026-12-27 run).

### Origin note

TreatYourAI began with Devin B. Royal's Coffee + Doughnut ASCII reward (2026-11-02/03) and the RAIRP concept; v1 launched as a free static site. This beta turns that idea into a structured recognition/feedback/evaluation record system while keeping the honest framing: positive-recognition signals and labeled feedback, never sentience or performance-improvement claims.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
