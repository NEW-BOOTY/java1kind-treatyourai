<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Architecture

TreatYourAI platform, v2.0.0-beta (local, TECHNICAL_BETA, not deployed). Production v1 (static site + Pages Function + KV) is untouched.

## Key decisions

### Zero-dependency Python 3.12 stdlib backend (`http.server` + `sqlite3`)

- **Rationale:** smallest possible supply chain (dependency surface = the Python standard library), runs anywhere Python 3.12 runs, no package installation, no build step, trivially auditable, and a first-class no-Docker path (`./start.sh`). Fits Devin's build-simple-and-inexpensive standard.
- **Tradeoffs:** `http.server` is not a high-concurrency production server; SQLite is single-writer. This is acceptable for beta/self-hosted evaluation and small teams, and is a stated limitation, not a hidden one. Horizontal scaling requires the adapter path below or a server swap behind the same API/protocol.
- **Portable core:** domain logic (tenancy, events, feedback, evaluations, recognition, quotas, audit chain) is kept independent of transport so it can be re-hosted (e.g., behind a production WSGI/ASGI server or a Cloudflare adapter) without changing the protocol or API contract.

### SQLite as system of record

One file = entire state; backup is a file copy (see BACKUP_AND_RECOVERY.md). WAL mode, foreign keys on, every tenant-owned row carries `organization_id` (see DATABASE_SCHEMA.md).

### Static dashboard served by the backend

Plain HTML/JS, no framework, no build step; talks to the same `/v1` API as SDKs and MCP. Nothing privileged is dashboard-only.

### Cloudflare adapter path (documented, NOT built)

A future adapter could map the portable core onto Cloudflare Workers + D1 (SQLite-compatible) + KV/R2 for assets, keeping the `/v1` API and protocol v1 envelope unchanged. This is a design path only: no adapter code exists in this build, and any deployment to Cloudflare (or anywhere public) requires Devin's explicit approval. Production v1 already runs on Cloudflare Pages; the platform must not be confused with it.

## Component diagram

```
                ┌─────────────┐   ┌──────────────┐   ┌─────────────┐
                │  Dashboard  │   │ SDKs         │   │ MCP client  │
                │ (static JS) │   │ Py / TS / Java│  │ (stdio)     │
                └──────┬──────┘   └──────┬───────┘   └──────┬──────┘
                       │  HTTPS (via reverse proxy in prod)│
                       │  Bearer session | API key (tya_)  │ env-scoped
                       │  X-Organization-Id                │ API key
                ┌──────▼─────────────────▼───────┐   ┌─────▼──────┐
                │  Backend (Python stdlib)       │◄──┤ MCP server │
                │  http.server · /v1 REST API    │   │ (stdio)    │
                │  auth · RBAC · quotas · audit  │   └────────────┘
                │  protocol v1 event envelope    │
                └──────────────┬─────────────────┘
                               │ sqlite3
                        ┌──────▼──────┐
                        │ SQLite file │  organizations, users, agents,
                        │ (WAL)       │  events, feedback, evaluations,
                        └─────────────┘  rewards, recognition, audit_log
```

Mermaid equivalent:

```mermaid
flowchart LR
  D[Dashboard] --> B[Backend /v1 API]
  S[SDKs Py/TS/Java] --> B
  M[MCP stdio server] --> B
  B --> DB[(SQLite)]
```

## Tenant model

- **Organization** is the tenant boundary. Every agent, event, feedback record, evaluation, custom reward, recognition, API key, and audit entry belongs to exactly one organization.
- **Users** join organizations via **memberships** with roles: `owner`, `admin`, `member`, `viewer`.
- Requests carry `X-Organization-Id`; the backend verifies membership (session auth) or key-to-organization binding (API-key auth) on every request. Cross-tenant access returns not-found/forbidden without leaking existence details beyond the structured error.
- Plan quotas (agents, events/month, members, API keys — configurable) are enforced per organization.

## Data flow (recognition example)

1. Client authenticates (session token or `tya_` API key) and selects an organization.
2. `POST /v1/recognition` (or an `agent.recognition.issued` event via `POST /v1/events`) is validated against protocol v1, checked for idempotency key replay, role, and quota.
3. Record + event + usage counter + hash-chained audit entry are written in one SQLite transaction.
4. Response returns the stored record with `correlation_id`; analytics aggregates read from the same tables (real aggregates only, no synthetic data).

## Cross-cutting

- Correlation IDs on every request/response and error (`{error:{code,message},correlation_id}`).
- Pagination `limit`/`offset` on list endpoints; structured errors; rate limiting per credential/IP.
- Audit log: append-only by application convention, hash-chained (each entry hashes the previous), verifiable via `GET /v1/audit/verify`. Tamper-evident, **not immutable**.
- Honest framing is architectural: recognition, feedback, evaluation, and authorization are separate resources; no code path converts recognition into privileges.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
