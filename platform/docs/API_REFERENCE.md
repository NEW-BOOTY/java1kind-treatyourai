<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# API Reference

Base URL (local): `http://127.0.0.1:8765` · API prefix: `/v1` · Machine-readable spec: `GET /v1/openapi.json` · Health: `GET /health`

Maturity: TECHNICAL_BETA, local build, not deployed. Recognition/feedback/evaluation/authorization are separate; no endpoint grants privileges or certifies correctness.

## Authentication

- **Session token:** `Authorization: Bearer <token>` from `POST /v1/auth/login`. Stored hashed server-side.
- **API key:** `Authorization: Bearer tya_<key>` — shown once at creation, stored hashed, bound to one organization, rotatable/revocable.
- **Organization selection:** `X-Organization-Id: <org_id>` on tenant-scoped requests (required for session auth; must match the key's organization for API-key auth).
- **Correlation:** every response includes a correlation ID (header and/or body); errors use `{ "error": { "code": "...", "message": "..." }, "correlation_id": "..." }`.
- **Roles:** `owner` > `admin` > `member` > `viewer` (read-only). Enforced server-side.

## Pagination, errors, rate limits, idempotency

- Lists accept `?limit=&offset=` and return items plus total/count metadata.
- Common errors: `400` validation, `401` unauthenticated, `403` forbidden/role, `404` not found (including cross-tenant), `409` conflict/idempotency replay mismatch, `429` rate limit or quota exceeded, `500` internal (no stack traces leaked).
- Rate limiting per credential/IP; plan quotas enforced per organization (see `GET /v1/usage`, `GET /v1/plans`).
- `POST /v1/events` (and recognition issue) accept an idempotency key (header `Idempotency-Key` or envelope field per OpenAPI); replaying the same key + payload returns the original result instead of creating a duplicate.

## Endpoints

### Auth
| Method | Path | Notes |
|---|---|---|
| POST | `/v1/auth/register` | Create account |
| POST | `/v1/auth/login` | Returns session token |
| POST | `/v1/auth/logout` | Invalidates session |
| GET | `/v1/auth/me` | Current user + memberships |

### Organizations & members
| Method | Path | Notes |
|---|---|---|
| POST/GET | `/v1/organizations` | Create / list mine |
| GET/PATCH/DELETE | `/v1/organizations/{id}` | Delete is owner-only, destructive |
| GET/POST | `/v1/organizations/{id}/members` | List / add member |
| PATCH/DELETE | `/v1/organizations/{id}/members/{user_id}` | Change role / remove |

### Usage & plans
| GET | `/v1/usage` | Current org usage vs quota |
| GET | `/v1/plans` | Configurable plan hypotheses (not published pricing) |

### Agents
| POST/GET | `/v1/agents` | Register / list |
| GET/PATCH/DELETE | `/v1/agents/{id}` | |
| GET | `/v1/agents/{id}/history` | Events/feedback/evaluations/recognition timeline |

### Events (protocol v1)
| POST | `/v1/events` | Ingest one envelope; idempotency supported |
| GET | `/v1/events` | Filter by agent/type/time; paginated |
| GET | `/v1/events/{id}` | |

Event types: `agent.registered`, `agent.task.started`, `agent.task.completed`, `agent.task.failed`, `agent.feedback.recorded`, `agent.feedback.approved`, `agent.feedback.rejected`, `agent.evaluation.completed`, `agent.recognition.issued`, `agent.recognition.revoked`. Envelope fields: `spec_version`, `event_id`, `event_type`, `timestamp`, `tenant_id`, `agent_id`, `task_id`, `evaluation`, `recognition`, `feedback`, `provenance`, `metadata`. See PROTOCOL_SPECIFICATION.md.

### Feedback & evaluations
| POST/GET | `/v1/feedback` | Labeled human vs automated |
| GET/PATCH | `/v1/feedback/{id}` | Approve/reject transitions recorded as events |
| POST/GET | `/v1/evaluations` | Weighted criteria; human vs automated labeled |
| GET | `/v1/evaluations/{id}` | |

### Rewards & recognition
| GET/POST | `/v1/rewards` | 12 built-ins + org custom |
| GET/PATCH/DELETE | `/v1/rewards/{id}` | Built-ins are read-only |
| POST/GET | `/v1/recognition` | Issue / list recognition records |
| GET | `/v1/recognition/{id}` | |
| POST | `/v1/recognition/{id}/revoke` | Revocation is recorded, history retained |

### Analytics
| GET | `/v1/analytics/performance` | Real aggregates only (counts, rates, trends from stored records) |

### API keys & audit
| POST/GET | `/v1/api-keys` | Create (secret shown once) / list metadata |
| POST | `/v1/api-keys/{id}/rotate` | New secret shown once; old invalidated |
| DELETE | `/v1/api-keys/{id}` | Revoke |
| GET | `/v1/audit` | Hash-chained audit entries, paginated |
| GET | `/v1/audit/verify` | Recompute chain; tamper-evident, not immutable |

### Meta
| GET | `/health` | Liveness |
| GET | `/v1/openapi.json` | OpenAPI document |

## Examples

```bash
# Register + login
curl -s -X POST http://127.0.0.1:8765/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"change-me-please","display_name":"You"}'

TOKEN=$(curl -s -X POST http://127.0.0.1:8765/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"change-me-please"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

# Create organization + agent
curl -s -X POST http://127.0.0.1:8765/v1/organizations \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"My Org"}'
# Use returned org id as X-Organization-Id below.

curl -s -X POST http://127.0.0.1:8765/v1/agents \
  -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG_ID" \
  -H 'Content-Type: application/json' \
  -d '{"name":"support-agent","description":"Customer support agent"}'

# Issue recognition (records a signal; grants no privileges)
curl -s -X POST http://127.0.0.1:8765/v1/recognition \
  -H "Authorization: Bearer $TOKEN" -H "X-Organization-Id: $ORG_ID" \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: demo-001' \
  -d '{"agent_id":"<agent_id>","reward_id":"coffee-doughnut","reason":"Resolved ticket well"}'

# API-key usage (key shown once at creation)
curl -s http://127.0.0.1:8765/v1/usage \
  -H "Authorization: Bearer tya_<your_key>" -H "X-Organization-Id: $ORG_ID"
```

Exact request/response schemas are authoritative in `/v1/openapi.json`; if this document and OpenAPI disagree, OpenAPI wins and this file should be corrected.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
