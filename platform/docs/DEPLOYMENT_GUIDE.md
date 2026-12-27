<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Deployment Guide

Current state: **local build only, TECHNICAL_BETA, not deployed.** Production v1 (https://rewards.java1kind.xyz, Cloudflare Pages project `treatyourai`) stays live and untouched. Nothing in this guide authorizes a deployment.

## Approval gates (Devin B. Royal)

Explicit approval from Devin is required before each of:

1. Any public deployment of the platform (any host, any domain/subdomain).
2. Any change to production v1, its DNS, or rewards.java1kind.xyz routing.
3. Enabling any billing provider, publishing prices, or accepting payments/terms.
4. Migrating v1 KV request data into the platform.
5. Publishing SDKs/packages, opening public signups, or announcing availability.

Until then: local/self-hosted evaluation only, $0 spend.

## Staged rollout (when approved)

- **Stage 0 — Local verification:** full test suite green (counts in TEST_REPORT.md), dashboard smoke journey, backup/restore round-trip, audit verify. No external exposure.
- **Stage 1 — Private staging:** single host, TLS reverse proxy, invite-only accounts, synthetic/seed data only. Verify tenant isolation, quotas, rate limits, key rotation/revocation.
- **Stage 2 — Limited pilot:** named pilot organizations only, written expectations (beta, no SLA, no compliance claims), daily backup verification, audit-chain checks.
- **Stage 3 — General availability:** only after security review (ideally penetration test), SSO/MFA decision, retention/export/deletion workflows, support process, and Devin's pricing/billing approval. Not scheduled; not implied by this document.

## Deployment mechanics (self-hosted shape)

- No-Docker: `./start.sh` under systemd/supervisor, backend bound to localhost, Caddy/Nginx TLS in front (SELF_HOSTING_GUIDE.md).
- Docker optional: image + persistent volume for the SQLite data directory.
- Config via environment variables; secrets from the host's secret store, never committed.
- Pre-deploy: backup current DB, run migrations against a copy, smoke-test `/health` and a login + recognition journey.
- Post-deploy: verify `/health`, `/v1/openapi.json`, audit verify, usage counters; watch logs for 5xx/429 anomalies.

## Cloudflare adapter path (documented, NOT built)

Future option: portable core on Cloudflare Workers + D1 (SQLite-compatible), static dashboard on Pages, same `/v1` API and protocol v1. This would be a new build + migration project requiring its own approval; it must not overwrite the v1 Pages project `treatyourai` or its KV namespace `treatyourai-requests` without an explicit cutover decision. No adapter code exists in this build.

## Rollback

- **App rollback:** stop service, restore previous code/checkout, restart. SQLite schema changes must be backward-compatible within a release or paired with a DB restore.
- **Data rollback:** restore the pre-deploy backup via `scripts/restore.sh` (BACKUP_AND_RECOVERY.md); accept that writes after the backup are lost — communicate that before deploying.
- **v1 safety:** platform rollback never touches v1; if a future cutover ever moves traffic, DNS/traffic rollback to the v1 Pages deployment is the first step, platform debugging second.

## Honest launch language

If/when announced: TECHNICAL_BETA, recognition/feedback/evaluation records, no authorization or correctness certification, no sentience/performance claims, no invented customers/revenue/compliance. Pricing only as Devin approves at that time.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
