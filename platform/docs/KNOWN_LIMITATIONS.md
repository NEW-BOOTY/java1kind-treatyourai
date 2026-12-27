<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Known Limitations

TreatYourAI platform v2.0.0-beta. Read this before evaluating, integrating, or quoting the product. Production v1 is a separate static site and has its own limits (ENGINEERING_BASELINE.md).

## Maturity and deployment

- TECHNICAL_BETA, local build, **not deployed, not production-qualified**. No SLA, no support commitment.
- No verified customers, revenue ($0), testimonials, or compliance certifications (no SOC 2/ISO/HIPAA/GDPR certification claimed).
- Pricing is a configurable hypothesis; billing is stubbed and cannot charge anyone.

## Product semantics (by design)

- Recognition, feedback, evaluation, and authorization are separate. Recognition never grants privileges, certifies correctness, or changes model weights.
- No claims about model sentience, feelings, motivation, or performance improvement. Any effect of recognition on a given system is the operator's empirical question.
- Analytics are descriptive aggregates of stored records, not causal evidence.

## Security

- No SSO/SAML/OIDC and no MFA yet; password + API key only. No email verification or CAPTCHA in beta registration.
- Backend serves plain HTTP; TLS must come from a reverse proxy. Never expose it directly to the internet.
- No penetration test or third-party security review has been performed.
- Audit log is hash-chained and tamper-evident, **not immutable**; a database writer can rewrite history (verification detects inconsistency only if the original chain head is known/trusted).
- Session/API-key hashing protects against DB-leak reuse, but a live host compromise compromises everything. Disk/backup encryption is operational, not built in.

## Scale and reliability

- Single-node SQLite, single writer; `http.server` concurrency is modest. Not designed for high-throughput or multi-host deployment.
- No HA, replication, sharding, queueing, or background job system.
- No load testing; performance ceilings are unquantified.
- Cloudflare Workers/D1 adapter path is documented only, not built.

## Data lifecycle

- Retention, export, and deletion tooling is minimal (API pagination + DB backup). Operators own their privacy/legal obligations.
- Organization deletion is destructive; there is no soft-delete/undo or point-in-time recovery beyond backups.
- v1 KV request data is not migrated; any migration needs Devin's approval and a retention decision.

## SDKs and MCP

- Java SDK is compile-unverified in the build VM; verify with JDK 17+ before use.
- SDKs are local-checkout only; no PyPI/npm/Maven Central publication.
- MCP server is stdio/local-process only; no hosted MCP endpoint.

## Operations

- Backup/restore round-trip tested locally 2026-12-27 (see TEST_REPORT.md); not tested under production load or against a hosted deployment.
- Observability is logs + `/health` + audit verify; no metrics/tracing/alerting stack included.
- Upgrades/migrations are manual; test on a backup copy first.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
