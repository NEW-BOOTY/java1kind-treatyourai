<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Security Assessment

Scope: production v1 findings (summary) and platform v2.0.0-beta controls/gaps. This is a self-assessment, **not** a penetration test and **not** a compliance certification. No SOC 2 / ISO / HIPAA / GDPR certification is claimed.

## v1 findings (production, static site)

- Attack surface is small: static page + one Pages Function (`functions/api/request.js`) + KV namespace `treatyourai-requests`.
- Form protections present: honeypot, link rejection, 5/IP/hour hashed-IP rate limit, no public read endpoint; owner reads via local `read_requests.py`.
- Gaps: no accounts/auth model (by design), no CAPTCHA, distributed form abuse only weakly bounded, no recorded CSP/security-headers audit, no retention/export/deletion workflow for requests, no audit trail. See ENGINEERING_BASELINE.md.

## Platform controls (implemented locally, beta)

- **Passwords:** PBKDF2-HMAC-SHA256 with per-user salt and a work factor appropriate for interactive login; plaintext passwords never stored or logged.
- **Sessions:** opaque bearer tokens; only a hash is stored server-side, so a database leak does not directly yield usable session tokens. Logout invalidates the session.
- **API keys:** `tya_`-prefixed, shown **once** at creation, stored hashed, scoped to one organization, rotatable and revocable.
- **RBAC:** organization roles `owner` / `admin` / `member` / `viewer` enforced server-side on every endpoint; viewer is read-only.
- **Tenant isolation:** `organization_id` on every tenant-owned row; membership/key binding checked per request; cross-tenant IDs do not resolve.
- **Rate limiting & quotas:** per-credential/IP rate limits; plan quotas enforced (agents, events, members, keys).
- **Input handling:** JSON schema-style validation of the protocol v1 envelope; parameterized SQL only (no string-built queries); output encoding in the dashboard (no raw HTML injection of user content).
- **Audit log:** hash-chained, append-only by convention, `GET /v1/audit/verify` recomputes the chain. **Tamper-evident, not immutable** — a DB writer can rewrite and re-chain; protect the DB file and backups accordingly.
- **Dependency surface:** Python 3.12 standard library only. No third-party packages to audit or patch; the runtime itself still needs OS/Python patching.
- **Idempotency:** idempotency keys on event ingestion prevent duplicate records from retries.
- **Error hygiene:** structured errors with correlation IDs; no stack traces or secrets in responses.

## Remaining gaps (explicit)

- **No SSO/SAML/OIDC, no MFA** yet. Password + API key only.
- **TLS is not terminated by the backend.** Put a reverse proxy (Caddy/Nginx/Cloudflare) in front for any non-localhost use; never expose plain HTTP publicly. See SELF_HOSTING_GUIDE.md.
- **No penetration test**, no third-party security review, no bug-bounty. Do not represent the platform as production-qualified.
- **Single-node SQLite:** file permissions are the last line of defense; encrypt disks/backups at rest operationally. No field-level encryption.
- **Session policy basics only:** no device management, no anomalous-login detection, no breached-password screening.
- **Abuse controls are basic:** rate limits and quotas, no CAPTCHA on registration, no email verification flow in beta.
- **Secrets management:** environment variables for configuration; no KMS/HSM integration.
- **Data lifecycle:** retention/export/deletion tooling is minimal in beta; operators are responsible for their legal obligations (privacy law compliance is not certified or automated).

## Operator guidance

Run behind TLS, restrict DB file permissions to the service account, back up encrypted, rotate API keys on personnel change, review audit verification regularly, and never gate real privileges on recognition records — authorization must remain a separate system with human review.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
