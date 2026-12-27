<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Engineering Baseline — Production v1 Inspection

Baseline for the TreatYourAI platform build. This document describes production v1 as found, before the platform work. The platform is a separate local build; v1 remains live and untouched.

## v1 architecture

- **Hosting:** Cloudflare Pages project `treatyourai`, https://rewards.java1kind.xyz.
- **Frontend:** single-page static HTML (inline CSS/JS), no build step, no framework.
- **Content:** 12-reward ASCII library, Coffee + Doughnut as flagship; generator with classic / certificate / prompt / JSON output styles; create-your-own rewards persisted in browser `localStorage`.
- **Backend:** one Cloudflare Pages Function, `functions/api/request.js`, accepting reward requests.
- **Storage:** Cloudflare KV namespace `treatyourai-requests`. No database, no accounts, no API.
- **Operations:** owner reads requests via local `read_requests.py`; a daily cron checks for new requests.

## Working features (v1)

- Browse/copy 12 built-in ASCII rewards; generate reward text in four styles.
- Create custom rewards locally (browser-only, not shared or synced).
- Submit a reward request via form; stored in KV for owner review.
- Abuse controls on the form: honeypot field, link rejection, 5 requests/IP/hour rate limit keyed on hashed IP, no public read endpoint.

## Technical debt

- Single-file frontend: content, presentation, and logic interleaved; no component boundaries, no tests, no CI.
- No schema/versioning for reward or request payloads; request shape is implicit in the form + Function.
- `localStorage` custom rewards are per-browser, unexportable by design, lost on cache clear.
- Owner tooling (`read_requests.py`) is a local script, not an admin surface; no audit trail of reads/actions.
- No observability beyond Cloudflare defaults and the daily request check.

## Vulnerabilities and gaps (v1)

No critical vulnerability is asserted here; the following are gaps relative to an enterprise platform:

- No authentication/authorization model at all (by design for a public static page, but it means no tenant data can exist).
- Form endpoint relies on honeypot + rate limit; no CAPTCHA, no signed submissions, KV write abuse is bounded only by the per-IP limit (distributed abuse not addressed).
- Hashed-IP rate limiting is privacy-conscious but weak against IP rotation; hashing without a documented salt/rotation policy should be reviewed if retained.
- No content-security policy review, dependency audit, or security headers audit recorded for the static site (headers file exists; contents not assessed in this baseline).
- No backup/restore story for KV requests beyond Cloudflare platform behavior.
- No data-retention, export, or deletion workflow for submitted requests.

## Missing enterprise capabilities

Accounts and organizations; RBAC; API keys; a versioned API and protocol; agent registry; task/feedback/evaluation/recognition records; analytics; audit log; usage metering and plan quotas; SDKs; MCP integration; self-hosting; backup/restore; tests and CI. The platform build addresses these locally at TECHNICAL_BETA maturity (see IMPLEMENTATION_STATUS.md).

## Deployment limits (v1)

- Static + one Function + KV: no server-side sessions, no relational queries, no transactions, eventual-consistency KV semantics.
- No staging environment documented; deploys go to the production Pages project.
- Rollback is Cloudflare Pages deployment history, manual.

## Migration needs (v1 → platform, future, gated)

1. **Content:** import the 12 built-in rewards verbatim (done in platform seed data); preserve Coffee + Doughnut flagship status.
2. **Requests:** existing KV requests are owner-review items, not platform records; migrate only with Devin's approval, with a retention/deletion decision first.
3. **Identity:** v1 has no users, so no account migration; platform accounts are net-new.
4. **Traffic/DNS:** any cutover of rewards.java1kind.xyz from v1 to a platform deployment is a production change requiring Devin's explicit approval (see DEPLOYMENT_GUIDE.md). Default: v1 stays live; platform is evaluated separately.
5. **Framing continuity:** keep the honest framing — recognition/feedback/evaluation/authorization separate; no sentience, weight-change, or performance-improvement claims; no fabricated customers/revenue/compliance.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
