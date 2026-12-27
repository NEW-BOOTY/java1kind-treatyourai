<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
# Test Report — TreatYourAI Platform v2.0.0-beta

Local build, TECHNICAL_BETA, not production-qualified, not deployed.
Production v1 (https://rewards.java1kind.xyz) untouched.

## Run record (2026-12-27, America/Chicago)

Environment: Linux VM, Python 3.12.3, Node v24.22.1, no JDK (javac absent).

| Suite | Command | Result |
| --- | --- | --- |
| Platform (unit + API integration) | `python3 -m unittest discover -s tests -v` | **25 run, 25 passed, 0 failed, 0 skipped** (~3.7s) |
| Python SDK | `cd sdk/python && python3 -m unittest discover -s tests` | **6 run, 6 passed** |
| TypeScript/JS SDK (JS runtime twin) | `cd sdk/typescript && node --test` | **6 run, 6 passed, 0 failed** |
| MCP server smoke | `cd mcp && python3 test_mcp.py` | **2 run, 2 passed** |
| End-to-end journey | fresh server + `python3 scripts/e2e_journey.py http://127.0.0.1:8877` | **13/13 steps passed** |
| Dashboard JS syntax | `node --check dashboard/app.js` | OK; dashboard files served 200 by backend |
| Java SDK compile | — | **Not run: no JDK in build VM.** Correct-by-inspection only. |
| TypeScript compile | — | **Not run: tsc not installed.** JS twin is the tested runtime. |

Total automated tests executed: **39 passed, 0 failed** (25 platform + 6 Python SDK + 6 JS SDK + 2 MCP), plus the 13-step e2e journey.

## Platform coverage (tests/test_platform.py)

Real HTTP server on an ephemeral port against a temp SQLite DB:
auth register/login/logout/me + wrong password + validation + duplicate email;
unauthenticated rejection with correlation ID; agent CRUD/status/history;
event submission, idempotency replay (same key returns original event, HTTP 200,
`idempotent_replay: true` — note: same key with a *different* payload also
returns the original; conflict detection is not implemented); malformed events
(bad type, missing agent, spec 2.0, bad timestamp, bad feedback kind) all 400;
feedback kinds mapping to recorded/approved/rejected events; 12 built-in rewards
preserved with flagship first; recognition issue/revoke/double-revoke 409;
custom rewards; evaluation weighted score (86.67 case) + out-of-range rejection
+ `verified: false`; analytics real aggregates + honest empty state;
cross-tenant agent/event/recognition access 404 and org-header spoofing 403;
viewer role read-only (writes/API keys/audit 403); last-owner protection 409;
API key lifecycle (shown once, hashed, rotate, revoke, viewer key cannot write);
audit hash-chain verify passes and direct DB tampering is detected at the
tampered sequence; usage metering + plan list; event quota enforcement 429;
rate limiting 429; backup → delete DB → restore round-trip with data + audit
chain verified; health + OpenAPI endpoints.

## Not covered / honest gaps

- No browser-driven dashboard test (files served + JS syntax-checked + API
  journey verified; visual/interaction QA still needed before any deploy).
- No load/performance testing, no penetration test, no accessibility audit.
- Java SDK and TypeScript source not compiled (see above).
- Docker image not built in this VM (Dockerfile/compose provided; no-Docker
  path is the verified one).

<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
