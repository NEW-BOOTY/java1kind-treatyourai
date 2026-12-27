<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Database Schema

SQLite (WAL mode, foreign keys enforced), accessed only via parameterized queries. The SQLite file is the entire platform state; back it up accordingly (BACKUP_AND_RECOVERY.md). Column lists below are the key columns; the migrations/DDL in `app/` are authoritative if they differ.

## Tenant isolation rule

Every tenant-owned table carries `organization_id`. Every query for tenant data filters by the authenticated organization; cross-tenant IDs return not-found. Users and sessions are global (a user may belong to multiple organizations); memberships bind users to tenants with roles.

## Tables

### organizations
`id` PK · `name` · `slug` unique · `plan` (configurable hypothesis key) · `created_at` · `updated_at`

### users
`id` PK · `email` unique · `display_name` · `password_hash` (PBKDF2, salted) · `created_at` · `updated_at`

### memberships
`id` PK · `organization_id` FK · `user_id` FK · `role` (`owner|admin|member|viewer`) · `created_at` · UNIQUE(`organization_id`,`user_id`) · index on `user_id`

### sessions
`id` PK · `user_id` FK · `token_hash` unique (hash only; raw token never stored) · `created_at` · `expires_at` · `revoked_at` nullable · index on `user_id`

### api_keys
`id` PK · `organization_id` FK · `name` · `key_prefix` (display, e.g. `tya_…`) · `key_hash` unique (secret shown once, stored hashed) · `created_by` FK users · `created_at` · `last_used_at` · `revoked_at` nullable · index on `organization_id`

### agents
`id` PK · `organization_id` FK · `name` · `description` · `status` · `metadata` JSON · `created_at` · `updated_at` · index on (`organization_id`,`status`)

### events
`id` PK (= protocol `event_id`) · `organization_id` FK · `agent_id` FK · `task_id` nullable · `event_type` · `spec_version` · `timestamp` · `payload` JSON (full envelope) · `idempotency_key` nullable · `created_at` · UNIQUE(`organization_id`,`idempotency_key`) where present · indexes on (`organization_id`,`agent_id`,`timestamp`), (`organization_id`,`event_type`,`timestamp`)

### feedback
`id` PK · `organization_id` FK · `agent_id` FK · `task_id` nullable · `source` (`human|automated`) · `rating` nullable · `body` · `status` (`recorded|approved|rejected`) · `created_by` · `created_at` · `updated_at` · index on (`organization_id`,`agent_id`,`created_at`)

### evaluations
`id` PK · `organization_id` FK · `agent_id` FK · `task_id` nullable · `source` (`human|automated`) · `criteria` JSON (weighted criteria + scores) · `overall_score` · `created_by` · `created_at` · index on (`organization_id`,`agent_id`,`created_at`)

### rewards
`id` PK · `organization_id` FK nullable (NULL = built-in) · `slug` · `name` · `ascii_art` · `description` · `is_builtin` · `created_at` · `updated_at` · UNIQUE(`organization_id`,`slug`) · 12 built-ins seeded, Coffee + Doughnut flagship; built-ins read-only via API

### recognition
`id` PK · `organization_id` FK · `agent_id` FK · `reward_id` FK · `task_id` nullable · `reason` · `issued_by` · `status` (`issued|revoked`) · `issued_at` · `revoked_at` nullable · `revoked_by` nullable · index on (`organization_id`,`agent_id`,`issued_at`)
Recognition is a recorded signal only — no privilege, certification, or weight-change semantics exist in the schema.

### audit_log
`id` PK · `organization_id` FK nullable (system entries) · `actor_type` (`user|api_key|system`) · `actor_id` · `action` · `resource_type` · `resource_id` · `detail` JSON · `prev_hash` · `entry_hash` · `created_at` · index on (`organization_id`,`created_at`)
Hash-chained: `entry_hash = H(prev_hash || canonical entry)`. Tamper-evident, **not immutable**.

### usage_counters
`id` PK · `organization_id` FK · `metric` (e.g. `events`, `agents`, `members`, `api_keys`) · `period` (e.g. `2026-12`) · `count` · `updated_at` · UNIQUE(`organization_id`,`metric`,`period`)

## Notes

- Timestamps stored as RFC 3339 UTC text.
- JSON columns hold protocol payloads/criteria/metadata; keep secrets and unnecessary personal data out of them.
- Deletes: organization deletion is destructive and owner-only; prefer revocation/status transitions (recognition, keys, sessions) that preserve history.
- Migrations must be additive within v1 where possible and tested against a backup copy before applying to a live file.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
