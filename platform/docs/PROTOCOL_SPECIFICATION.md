<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Protocol Specification — TreatYourAI Event Protocol v1

Origin: RAIRP concept and Devin's Coffee + Doughnut ASCII reward (2026-11-02/03). The protocol records recognition, feedback, and evaluation signals for agents. It does **not** define authorization, does not certify correctness, and makes no claim about model weights, sentience, or performance improvement.

## Envelope

Every event is one JSON object:

```json
{
  "spec_version": "1.0",
  "event_id": "evt_01J...",
  "event_type": "agent.recognition.issued",
  "timestamp": "2026-12-27T12:00:00Z",
  "tenant_id": "<organization_id>",
  "agent_id": "<agent_id>",
  "task_id": "<optional task id>",
  "evaluation": null,
  "recognition": { "reward_id": "coffee-doughnut", "reason": "Resolved ticket well" },
  "feedback": null,
  "provenance": { "source": "human", "actor_id": "<user_id>", "client": "dashboard" },
  "metadata": {}
}
```

| Field | Required | Meaning |
|---|---|---|
| `spec_version` | yes | Protocol version, `"1.0"` for v1 |
| `event_id` | yes | Unique ID; also the natural idempotency anchor |
| `event_type` | yes | One of the 10 types below |
| `timestamp` | yes | RFC 3339 UTC, when the event occurred |
| `tenant_id` | yes | Organization (tenant) boundary; must match authenticated org |
| `agent_id` | yes* | Subject agent (*registration events carry the new agent) |
| `task_id` | no | Correlates task lifecycle + feedback/evaluation/recognition |
| `evaluation` | per type | Weighted-criteria result; labeled human vs automated |
| `recognition` | per type | Reward reference + reason; a signal, never a privilege |
| `feedback` | per type | Labeled feedback payload |
| `provenance` | yes | Who/what produced this: source, actor, client; human vs automated must be explicit |
| `metadata` | no | Free-form object; keep small, no secrets, no personal data beyond need |

## Event types (10)

1. `agent.registered`
2. `agent.task.started`
3. `agent.task.completed`
4. `agent.task.failed`
5. `agent.feedback.recorded`
6. `agent.feedback.approved`
7. `agent.feedback.rejected`
8. `agent.evaluation.completed`
9. `agent.recognition.issued`
10. `agent.recognition.revoked`

Lifecycle notes: feedback approval/rejection and recognition revocation are new events, never edits to history. A revoked recognition remains visible as issued-then-revoked.

## Schemas and examples

JSON Schemas and example payloads live under `docs/protocol/` (maintained by the coordinator):

- `docs/protocol/event-envelope.schema.json` — envelope schema
- `docs/protocol/examples/*.json` — one example per event type (expected: `agent-registered.json`, `agent-task-started.json`, `agent-task-completed.json`, `agent-task-failed.json`, `agent-feedback-recorded.json`, `agent-feedback-approved.json`, `agent-feedback-rejected.json`, `agent-evaluation-completed.json`, `agent-recognition-issued.json`, `agent-recognition-revoked.json`)

If a schema/example file is absent, this specification is the fallback; do not invent schema details beyond it.

## Versioning and compatibility

- `spec_version` uses `MAJOR.MINOR`. Within v1.x: additive optional fields and new event types are minor changes; consumers must ignore unknown fields and tolerate unknown event types by storing/skipping, not crashing.
- Removing/renaming fields, changing semantics, or tightening required fields is a major change (`2.0`) requiring a new spec version and migration notes.
- Producers must not reuse an `event_id` for a different payload.

## Idempotency

Ingestion accepts an idempotency key (`Idempotency-Key` header) and deduplicates on `event_id` within a tenant. Same key + same payload → original result, no duplicate. Same key + different payload → `409`. Retries are therefore safe.

## Provenance

`provenance.source` distinguishes `human`, `automated`, and `system`. Automated evaluations/feedback must be labeled as such end-to-end (API, dashboard, analytics, exports) — never presented as human judgment.

## Retention and export

Beta retention is operator-controlled: events persist in SQLite until the operator deletes them or the organization. Export is via the paginated `GET /v1/events` API (JSON) and database backup; there is no proprietary lock-in format. Operators are responsible for retention/deletion policy and legal compliance; no certification is claimed.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
