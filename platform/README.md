<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# TreatYourAI Platform (v2.0.0-beta, local)

TreatYourAI is a recognition, feedback, and evaluation record system for AI agents and the people and systems that work with them. It records tasks, feedback, evaluations, and recognition events in a structured, auditable form — including the original ASCII reward library (Coffee + Doughnut flagship) from production v1.

**Owner:** Devin B. Royal / JAVA1KIND™
**Origin:** Devin's Coffee + Doughnut ASCII reward, 2026-11-02/03; RAIRP concept.
**Production v1:** https://rewards.java1kind.xyz (Cloudflare Pages project `treatyourai`) — a static single-page site with a 12-reward ASCII library, generator, create-your-own (localStorage), and a request form. **This platform does not replace, modify, or deploy over v1.** It is a separate local build.

## Maturity and honest limits

- **TECHNICAL_BETA. Not production-qualified. Not deployed.**
- No verified customers, revenue, or compliance certifications are claimed.
- Recognition, feedback, evaluation, and authorization are **separate concepts**. A reward/recognition record never grants privileges, never certifies correctness, and never changes model weights.
- No claims are made about model sentience, feelings, or performance improvement from rewards. TreatYourAI records positive-recognition signals and labeled feedback; whether that improves any given system is an empirical question for its operator.
- The audit log is **tamper-evident** (hash-chained), **not immutable**. An operator with database write access can rewrite history; verification detects inconsistency, it does not prevent it.
- Pricing in this codebase (Community free / Developer $29/mo / Professional $149/mo / Enterprise custom) is a **configurable hypothesis only** — not published, no billing provider enabled, no charges possible. See `docs/BILLING_IMPLEMENTATION.md`.
- Single-node SQLite design. No SSO/MFA yet, no penetration test, TLS is the reverse proxy's job. See `docs/KNOWN_LIMITATIONS.md` and `docs/SECURITY_ASSESSMENT.md`.

## Quickstart (no Docker — first-class path)

Requirements: Python 3.12+ (standard library only; zero third-party dependencies).

```bash
cd platform
./start.sh
# then open http://127.0.0.1:8765
```

`start.sh` initializes the SQLite database if needed and starts the backend, which also serves the static dashboard. Register an account in the dashboard, create an organization, register an agent, and issue your first recognition event. API base: `http://127.0.0.1:8765/v1`. Health: `GET /health`. OpenAPI: `GET /v1/openapi.json`.

## Docker (optional, never required)

```bash
cd platform
docker compose up --build   # if compose file present in your checkout
# or: docker build -t treatyourai . && docker run -p 8765:8765 -v treatyourai-data:/data treatyourai
```

Persist the data volume; the SQLite file is the entire state. See `docs/SELF_HOSTING_GUIDE.md`.

## What is in the box

- **Backend:** zero-dependency Python 3.12 stdlib (`http.server` + `sqlite3`), REST API under `/v1`, protocol v1 event envelope.
- **Dashboard:** static HTML/JS served by the backend (no build step).
- **SDKs:** Python, TypeScript, Java under `sdk/`.
- **MCP server:** stdio server under `mcp/` (7 tools).
- **Scripts:** `start.sh`, `scripts/backup.sh`, `scripts/restore.sh`.
- **Rewards:** the 12 built-in ASCII rewards from v1 are preserved; organizations can add custom rewards.

## Repository layout

```
platform/
  README.md            this file
  start.sh             no-Docker entry point
  app/                 backend (stdlib Python)
  dashboard/           static HTML/JS dashboard
  sdk/python/          Python SDK
  sdk/typescript/      TypeScript SDK
  sdk/java/            Java SDK
  mcp/                 MCP stdio server
  scripts/             backup.sh, restore.sh
  tests/               test suite
  docs/                documentation (index below)
    protocol/          JSON Schemas + examples (coordinator-maintained)
```

## Documentation index

| Document | Contents |
|---|---|
| [ENGINEERING_BASELINE.md](docs/ENGINEERING_BASELINE.md) | v1 inspection: architecture, debt, gaps, migration needs |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Design decisions, component diagram, tenant model, data flow |
| [SECURITY_ASSESSMENT.md](docs/SECURITY_ASSESSMENT.md) | v1 findings, platform controls, remaining gaps |
| [IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) | Phase-by-phase status vs directive |
| [API_REFERENCE.md](docs/API_REFERENCE.md) | Every endpoint, auth, examples, errors |
| [PROTOCOL_SPECIFICATION.md](docs/PROTOCOL_SPECIFICATION.md) | Event envelope, 10 event types, versioning |
| [DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | Tables, columns, indexes, tenant isolation |
| [SDK_DOCUMENTATION.md](docs/SDK_DOCUMENTATION.md) | Python / TypeScript / Java SDKs |
| [MCP_DOCUMENTATION.md](docs/MCP_DOCUMENTATION.md) | MCP tools, configuration, security scoping |
| [SELF_HOSTING_GUIDE.md](docs/SELF_HOSTING_GUIDE.md) | No-Docker and Docker hosting, env vars, TLS |
| [DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) | Staged rollout, approval gates, rollback |
| [BACKUP_AND_RECOVERY.md](docs/BACKUP_AND_RECOVERY.md) | Backup/restore scripts and verification |
| [BILLING_IMPLEMENTATION.md](docs/BILLING_IMPLEMENTATION.md) | Plans (hypotheses), metering, quotas, stub interface |
| [COMMERCIAL_PRODUCT_SPECIFICATION.md](docs/COMMERCIAL_PRODUCT_SPECIFICATION.md) | Positioning, personas, plans, OEM options |
| [TEST_REPORT.md](docs/TEST_REPORT.md) | Test categories and results |
| [RELEASE_NOTES.md](docs/RELEASE_NOTES.md) | v2.0.0-beta notes |
| [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | Explicit limitation list |

## Core separation (read this before integrating)

1. **Recognition** — a recorded positive signal (e.g., an ASCII reward issued to an agent for a task).
2. **Feedback** — labeled human or automated commentary/ratings on work.
3. **Evaluation** — structured scoring against weighted criteria, labeled human vs automated.
4. **Authorization** — permission to act. **TreatYourAI does not grant authorization.** Never gate privileges on recognition counts without your own authorization layer and human review.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
