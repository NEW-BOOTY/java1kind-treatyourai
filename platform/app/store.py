# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""SQLite-backed domain store for the TreatYourAI platform.

Tenant isolation: every tenant-owned row carries organization_id and every
query in this module is scoped by it. Cross-tenant ids therefore behave as
"not found", never as another tenant's data.

Audit log: append-only rows chained with SHA-256 (each row hashes the
previous row's hash plus its own canonical content). This is tamper-EVIDENT,
not immutable: anyone with raw DB write access could rewrite the chain,
which verification would then need an external anchor to detect. Documented
honestly in docs/SECURITY_ASSESSMENT.md.
"""
import hashlib
import json
import sqlite3
import threading
import time

from . import protocol, security
from .config import ROLE_RANK
from .rewards_data import BUILTIN_REWARDS, REWARD_LEVELS

SCHEMA = """
CREATE TABLE IF NOT EXISTS organizations(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, plan TEXT NOT NULL DEFAULT 'community',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(
  id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL DEFAULT '',
  password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS memberships(
  organization_id TEXT NOT NULL, user_id TEXT NOT NULL, role TEXT NOT NULL,
  created_at TEXT NOT NULL, PRIMARY KEY(organization_id, user_id));
CREATE TABLE IF NOT EXISTS sessions(
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL, expires_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS api_keys(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, name TEXT NOT NULL,
  prefix TEXT NOT NULL, key_hash TEXT NOT NULL UNIQUE, role TEXT NOT NULL,
  created_by TEXT, created_at TEXT NOT NULL, revoked_at TEXT, last_used_at TEXT);
CREATE TABLE IF NOT EXISTS agents(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
  provider TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active',
  metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, agent_id TEXT NOT NULL,
  task_id TEXT, event_type TEXT NOT NULL, spec_version TEXT NOT NULL,
  timestamp TEXT NOT NULL, payload_json TEXT NOT NULL,
  idempotency_key TEXT, created_at TEXT NOT NULL,
  UNIQUE(organization_id, idempotency_key));
CREATE TABLE IF NOT EXISTS feedback(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, agent_id TEXT NOT NULL,
  task_id TEXT, kind TEXT NOT NULL, category TEXT NOT NULL DEFAULT '',
  message TEXT NOT NULL DEFAULT '', score REAL, actor TEXT NOT NULL,
  event_id TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS evaluations(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, agent_id TEXT NOT NULL,
  task_id TEXT, evaluator_type TEXT NOT NULL, criteria_json TEXT NOT NULL,
  weighted_score REAL NOT NULL, notes TEXT NOT NULL DEFAULT '',
  actor TEXT NOT NULL, event_id TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rewards(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, name TEXT NOT NULL,
  art TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT 'custom',
  created_by TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recognition(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, agent_id TEXT NOT NULL,
  reward_id TEXT NOT NULL, reward_name TEXT NOT NULL, level TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
  task_id TEXT, status TEXT NOT NULL DEFAULT 'issued', issued_by TEXT NOT NULL,
  event_id TEXT, created_at TEXT NOT NULL, revoked_at TEXT, revoke_reason TEXT);
CREATE TABLE IF NOT EXISTS audit_log(
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, seq INTEGER NOT NULL,
  actor TEXT NOT NULL, operation TEXT NOT NULL, resource_type TEXT NOT NULL,
  resource_id TEXT, detail_json TEXT NOT NULL DEFAULT '{}',
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE(organization_id, seq));
CREATE TABLE IF NOT EXISTS usage_counters(
  organization_id TEXT NOT NULL, period TEXT NOT NULL,
  events INTEGER NOT NULL DEFAULT 0, api_requests INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(organization_id, period));
CREATE INDEX IF NOT EXISTS idx_events_org ON events(organization_id, created_at);
CREATE INDEX IF NOT EXISTS idx_agents_org ON agents(organization_id);
CREATE INDEX IF NOT EXISTS idx_audit_org ON audit_log(organization_id, seq);
"""


class StoreError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _row_dict(row):
    return dict(row) if row is not None else None


class Store:
    def __init__(self, config):
        self.config = config
        self.lock = threading.RLock()
        self.db = sqlite3.connect(config.db_path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.lock:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.executescript(SCHEMA)
            self.db.commit()

    def close(self):
        with self.lock:
            self.db.close()

    # -- helpers ---------------------------------------------------------
    def _one(self, sql, params=()):
        with self.lock:
            return _row_dict(self.db.execute(sql, params).fetchone())

    def _all(self, sql, params=()):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, params).fetchall()]

    def _write(self, sql, params=()):
        with self.lock:
            self.db.execute(sql, params)
            self.db.commit()

    def period(self):
        return protocol.utcnow_iso()[:7]  # YYYY-MM

    # -- audit -----------------------------------------------------------
    def audit(self, org_id, actor, operation, resource_type, resource_id=None, detail=None):
        with self.lock:
            last = self._one(
                "SELECT seq, hash FROM audit_log WHERE organization_id=? "
                "ORDER BY seq DESC LIMIT 1", (org_id,))
            seq = (last["seq"] + 1) if last else 1
            prev = last["hash"] if last else "GENESIS"
            entry = {
                "id": protocol.new_id(), "organization_id": org_id, "seq": seq,
                "actor": actor, "operation": operation,
                "resource_type": resource_type, "resource_id": resource_id,
                "detail": detail or {}, "created_at": protocol.utcnow_iso(),
            }
            canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
            entry_hash = hashlib.sha256((prev + canonical).encode("utf-8")).hexdigest()
            self.db.execute(
                "INSERT INTO audit_log(id,organization_id,seq,actor,operation,"
                "resource_type,resource_id,detail_json,prev_hash,hash,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (entry["id"], org_id, seq, actor, operation, resource_type,
                 resource_id, json.dumps(entry["detail"], sort_keys=True),
                 prev, entry_hash, entry["created_at"]))
            self.db.commit()
            return entry["id"]

    def list_audit(self, org_id, limit, offset):
        rows = self._all(
            "SELECT * FROM audit_log WHERE organization_id=? ORDER BY seq DESC "
            "LIMIT ? OFFSET ?", (org_id, limit, offset))
        total = self._one("SELECT COUNT(*) AS c FROM audit_log WHERE organization_id=?",
                          (org_id,))["c"]
        for r in rows:
            r["detail"] = json.loads(r.pop("detail_json"))
        return rows, total

    def verify_audit(self, org_id):
        rows = self._all(
            "SELECT * FROM audit_log WHERE organization_id=? ORDER BY seq ASC", (org_id,))
        prev = "GENESIS"
        for r in rows:
            entry = {
                "id": r["id"], "organization_id": org_id, "seq": r["seq"],
                "actor": r["actor"], "operation": r["operation"],
                "resource_type": r["resource_type"], "resource_id": r["resource_id"],
                "detail": json.loads(r["detail_json"]), "created_at": r["created_at"],
            }
            canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
            expect = hashlib.sha256((prev + canonical).encode("utf-8")).hexdigest()
            if r["prev_hash"] != prev or r["hash"] != expect:
                return {"valid": False, "entries": len(rows), "first_bad_seq": r["seq"]}
            prev = r["hash"]
        return {"valid": True, "entries": len(rows), "first_bad_seq": None}

    # -- usage / quotas --------------------------------------------------
    def usage(self, org_id):
        org = self.get_organization(org_id)
        plan = self.config.plans[org["plan"]]
        row = self._one(
            "SELECT * FROM usage_counters WHERE organization_id=? AND period=?",
            (org_id, self.period())) or {"events": 0, "api_requests": 0}
        agents = self._one(
            "SELECT COUNT(*) AS c FROM agents WHERE organization_id=?", (org_id,))["c"]
        return {
            "organization_id": org_id, "plan": org["plan"], "period": self.period(),
            "events_used": row["events"], "events_quota": plan["events_per_month"],
            "api_requests_used": row["api_requests"],
            "api_requests_quota": plan["api_requests_per_month"],
            "agents_used": agents, "agents_quota": plan["agents"],
        }

    def bump_usage(self, org_id, events=0, api_requests=0):
        with self.lock:
            self.db.execute(
                "INSERT INTO usage_counters(organization_id,period,events,api_requests) "
                "VALUES(?,?,?,?) ON CONFLICT(organization_id,period) DO UPDATE SET "
                "events=events+excluded.events, api_requests=api_requests+excluded.api_requests",
                (org_id, self.period(), events, api_requests))
            self.db.commit()

    def check_event_quota(self, org_id):
        u = self.usage(org_id)
        if u["events_quota"] is not None and u["events_used"] >= u["events_quota"]:
            raise StoreError("quota_exceeded",
                             "Monthly event quota reached for plan '%s'" % u["plan"], 429)

    def check_api_quota(self, org_id):
        u = self.usage(org_id)
        if u["api_requests_quota"] is not None \
                and u["api_requests_used"] >= u["api_requests_quota"]:
            raise StoreError("quota_exceeded",
                             "Monthly API request quota reached for plan '%s'" % u["plan"],
                             429)

    # -- organizations / users -------------------------------------------
    def create_organization(self, name, plan=None):
        org = {"id": protocol.new_id(), "name": name,
               "plan": plan or self.config.default_plan,
               "created_at": protocol.utcnow_iso()}
        if org["plan"] not in self.config.plans:
            raise StoreError("invalid_plan", "Unknown plan: %s" % org["plan"])
        self._write("INSERT INTO organizations(id,name,plan,created_at) VALUES(?,?,?,?)",
                    (org["id"], org["name"], org["plan"], org["created_at"]))
        return org

    def get_organization(self, org_id):
        org = self._one("SELECT * FROM organizations WHERE id=?", (org_id,))
        if not org:
            raise StoreError("not_found", "Organization not found", 404)
        return org

    def register_user(self, email, password, display_name, organization_name):
        email = email.strip().lower()
        if self._one("SELECT id FROM users WHERE email=?", (email,)):
            raise StoreError("email_taken", "An account with that email already exists", 409)
        user = {"id": protocol.new_id(), "email": email,
                "display_name": display_name or "",
                "created_at": protocol.utcnow_iso()}
        self._write(
            "INSERT INTO users(id,email,display_name,password_hash,created_at) "
            "VALUES(?,?,?,?,?)",
            (user["id"], email, user["display_name"],
             security.hash_password(password, self.config.pbkdf2_iterations),
             user["created_at"]))
        org = self.create_organization(organization_name or (display_name or email))
        self.add_member(org["id"], user["id"], "owner")
        self.audit(org["id"], "user:" + user["id"], "organization.created",
                   "organization", org["id"])
        token = self.create_session(user["id"])
        return user, org, token

    def authenticate_user(self, email, password):
        row = self._one("SELECT * FROM users WHERE email=?", (email.strip().lower(),))
        if not row or not security.verify_password(password, row["password_hash"]):
            raise StoreError("invalid_credentials", "Email or password is incorrect", 401)
        user = {k: row[k] for k in ("id", "email", "display_name", "created_at")}
        return user, self.create_session(user["id"])

    def create_session(self, user_id):
        token = security.new_session_token()
        self._write(
            "INSERT INTO sessions(id,user_id,token_hash,created_at,expires_at) "
            "VALUES(?,?,?,?,?)",
            (protocol.new_id(), user_id, security.hash_secret(token),
             protocol.utcnow_iso(), time.time() + self.config.session_ttl_seconds))
        return token

    def user_for_session(self, token):
        row = self._one(
            "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=? AND s.expires_at>?", (security.hash_secret(token),
                                                       time.time()))
        if not row:
            return None
        return {k: row[k] for k in ("id", "email", "display_name", "created_at")}

    def revoke_session(self, token):
        self._write("DELETE FROM sessions WHERE token_hash=?",
                    (security.hash_secret(token),))

    def memberships_for_user(self, user_id):
        return self._all(
            "SELECT o.id, o.name, o.plan, m.role FROM memberships m "
            "JOIN organizations o ON o.id=m.organization_id WHERE m.user_id=? "
            "ORDER BY o.created_at", (user_id,))

    def membership(self, org_id, user_id):
        return self._one(
            "SELECT * FROM memberships WHERE organization_id=? AND user_id=?",
            (org_id, user_id))

    def add_member(self, org_id, user_id, role):
        if role not in ROLE_RANK:
            raise StoreError("invalid_role", "Role must be one of %s" % ", ".join(ROLE_RANK))
        self._write(
            "INSERT INTO memberships(organization_id,user_id,role,created_at) "
            "VALUES(?,?,?,?) ON CONFLICT(organization_id,user_id) DO UPDATE SET role=excluded.role",
            (org_id, user_id, role, protocol.utcnow_iso()))

    def add_member_by_email(self, org_id, email, role, actor):
        row = self._one("SELECT id, email, display_name FROM users WHERE email=?",
                        (email.strip().lower(),))
        if not row:
            raise StoreError("user_not_found",
                             "No registered user with that email. Ask them to register first.",
                             404)
        self.add_member(org_id, row["id"], role)
        self.audit(org_id, actor, "member.added", "user", row["id"], {"role": role})
        return {**row, "role": role}

    def list_members(self, org_id):
        return self._all(
            "SELECT u.id, u.email, u.display_name, m.role, m.created_at FROM memberships m "
            "JOIN users u ON u.id=m.user_id WHERE m.organization_id=? ORDER BY m.created_at",
            (org_id,))

    def set_member_role(self, org_id, user_id, role, actor):
        if not self.membership(org_id, user_id):
            raise StoreError("not_found", "Member not found", 404)
        if role != "owner":
            owners = self._one(
                "SELECT COUNT(*) AS c FROM memberships WHERE organization_id=? AND role='owner'",
                (org_id,))["c"]
            current = self.membership(org_id, user_id)
            if current["role"] == "owner" and owners <= 1:
                raise StoreError("last_owner", "Cannot demote the last owner", 409)
        self.add_member(org_id, user_id, role)
        self.audit(org_id, actor, "member.role_changed", "user", user_id, {"role": role})

    def remove_member(self, org_id, user_id, actor):
        current = self.membership(org_id, user_id)
        if not current:
            raise StoreError("not_found", "Member not found", 404)
        if current["role"] == "owner":
            owners = self._one(
                "SELECT COUNT(*) AS c FROM memberships WHERE organization_id=? AND role='owner'",
                (org_id,))["c"]
            if owners <= 1:
                raise StoreError("last_owner", "Cannot remove the last owner", 409)
        self._write("DELETE FROM memberships WHERE organization_id=? AND user_id=?",
                    (org_id, user_id))
        self.audit(org_id, actor, "member.removed", "user", user_id)

    # -- API keys ----------------------------------------------------------
    def create_api_key(self, org_id, name, role, actor):
        if role not in ROLE_RANK or role == "owner":
            raise StoreError("invalid_role",
                             "API key role must be viewer, member, or admin")
        key = security.new_api_key()
        record = {"id": protocol.new_id(), "organization_id": org_id, "name": name,
                  "prefix": security.api_key_display_prefix(key), "role": role,
                  "created_at": protocol.utcnow_iso(), "revoked_at": None,
                  "last_used_at": None}
        self._write(
            "INSERT INTO api_keys(id,organization_id,name,prefix,key_hash,role,"
            "created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (record["id"], org_id, name, record["prefix"], security.hash_secret(key),
             role, actor, record["created_at"]))
        self.audit(org_id, actor, "api_key.created", "api_key", record["id"],
                   {"name": name, "role": role})
        return {**record, "key": key}  # shown once, never stored in plaintext

    def list_api_keys(self, org_id):
        return self._all(
            "SELECT id,organization_id,name,prefix,role,created_at,revoked_at,last_used_at "
            "FROM api_keys WHERE organization_id=? ORDER BY created_at", (org_id,))

    def revoke_api_key(self, org_id, key_id, actor):
        row = self._one("SELECT * FROM api_keys WHERE id=? AND organization_id=?",
                        (key_id, org_id))
        if not row:
            raise StoreError("not_found", "API key not found", 404)
        self._write("UPDATE api_keys SET revoked_at=? WHERE id=?",
                    (protocol.utcnow_iso(), key_id))
        self.audit(org_id, actor, "api_key.revoked", "api_key", key_id)

    def rotate_api_key(self, org_id, key_id, actor):
        row = self._one("SELECT * FROM api_keys WHERE id=? AND organization_id=?",
                        (key_id, org_id))
        if not row:
            raise StoreError("not_found", "API key not found", 404)
        self.revoke_api_key(org_id, key_id, actor)
        return self.create_api_key(org_id, row["name"], row["role"], actor)

    def api_key_principal(self, key):
        row = self._one(
            "SELECT * FROM api_keys WHERE key_hash=? AND revoked_at IS NULL",
            (security.hash_secret(key),))
        if not row:
            return None
        self._write("UPDATE api_keys SET last_used_at=? WHERE id=?",
                    (protocol.utcnow_iso(), row["id"]))
        return row

    # -- agents ------------------------------------------------------------
    def create_agent(self, org_id, data, actor):
        u = self.usage(org_id)
        if u["agents_quota"] is not None and u["agents_used"] >= u["agents_quota"]:
            raise StoreError("quota_exceeded",
                             "Agent limit reached for plan '%s'" % u["plan"], 429)
        now = protocol.utcnow_iso()
        agent = {"id": protocol.new_id(), "organization_id": org_id,
                 "name": data["name"], "description": data.get("description", ""),
                 "model": data.get("model", ""), "provider": data.get("provider", ""),
                 "status": "active", "metadata": data.get("metadata") or {},
                 "created_at": now, "updated_at": now}
        self._write(
            "INSERT INTO agents(id,organization_id,name,description,model,provider,"
            "status,metadata_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (agent["id"], org_id, agent["name"], agent["description"], agent["model"],
             agent["provider"], agent["status"], json.dumps(agent["metadata"]), now, now))
        self._record_event(org_id, {"event_type": "agent.registered",
                                    "agent_id": agent["id"], "metadata": {}},
                           actor, count_usage=False)
        self.audit(org_id, actor, "agent.registered", "agent", agent["id"],
                   {"name": agent["name"]})
        return agent

    def _agent_row(self, row):
        if not row:
            return None
        row["metadata"] = json.loads(row.pop("metadata_json"))
        return row

    def get_agent(self, org_id, agent_id):
        agent = self._agent_row(self._one(
            "SELECT * FROM agents WHERE id=? AND organization_id=?", (agent_id, org_id)))
        if not agent:
            raise StoreError("not_found", "Agent not found", 404)
        return agent

    def list_agents(self, org_id, status=None, limit=50, offset=0):
        sql = "SELECT * FROM agents WHERE organization_id=?"
        params = [org_id]
        if status:
            sql += " AND status=?"
            params.append(status)
        total = self._one(sql.replace("SELECT *", "SELECT COUNT(*) AS c"), params)["c"]
        rows = self._all(sql + " ORDER BY created_at LIMIT ? OFFSET ?",
                         params + [limit, offset])
        return [self._agent_row(r) for r in rows], total

    def update_agent(self, org_id, agent_id, data, actor):
        agent = self.get_agent(org_id, agent_id)
        for field_name in ("name", "description", "model", "provider", "status"):
            if field_name in data and data[field_name] is not None:
                agent[field_name] = data[field_name]
        if agent["status"] not in ("active", "paused", "retired"):
            raise StoreError("invalid_status", "status must be active, paused, or retired")
        if "metadata" in data and isinstance(data["metadata"], dict):
            agent["metadata"] = data["metadata"]
        agent["updated_at"] = protocol.utcnow_iso()
        self._write(
            "UPDATE agents SET name=?,description=?,model=?,provider=?,status=?,"
            "metadata_json=?,updated_at=? WHERE id=? AND organization_id=?",
            (agent["name"], agent["description"], agent["model"], agent["provider"],
             agent["status"], json.dumps(agent["metadata"]), agent["updated_at"],
             agent_id, org_id))
        self.audit(org_id, actor, "agent.updated", "agent", agent_id)
        return agent

    def agent_history(self, org_id, agent_id, limit=50, offset=0):
        self.get_agent(org_id, agent_id)
        return self.list_events(org_id, agent_id=agent_id, limit=limit, offset=offset)

    # -- events --------------------------------------------------------------
    def _record_event(self, org_id, envelope, actor, count_usage=True):
        event_id = protocol.new_id()
        now = protocol.utcnow_iso()
        payload = {
            "spec_version": envelope.get("spec_version", protocol.SPEC_VERSION),
            "event_id": event_id,
            "event_type": envelope["event_type"],
            "timestamp": envelope.get("timestamp") or now,
            "tenant_id": org_id,
            "agent_id": envelope["agent_id"],
            "task_id": envelope.get("task_id"),
            "evaluation": envelope.get("evaluation"),
            "recognition": envelope.get("recognition"),
            "feedback": envelope.get("feedback"),
            "provenance": {**(envelope.get("provenance") or {}),
                           "actor": actor, "received_at": now,
                           "source": (envelope.get("provenance") or {}).get(
                               "source", "treatyourai-api")},
            "metadata": envelope.get("metadata") or {},
        }
        with self.lock:
            self.db.execute(
                "INSERT INTO events(id,organization_id,agent_id,task_id,event_type,"
                "spec_version,timestamp,payload_json,idempotency_key,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (event_id, org_id, payload["agent_id"], payload["task_id"],
                 payload["event_type"], payload["spec_version"], payload["timestamp"],
                 json.dumps(payload), envelope.get("idempotency_key"), now))
            self.db.commit()
        if count_usage:
            self.bump_usage(org_id, events=1)
        return payload

    def submit_event(self, org_id, payload, actor, idempotency_key=None):
        envelope = protocol.validate_event(payload)
        if idempotency_key:
            envelope["idempotency_key"] = idempotency_key
        self.get_agent(org_id, envelope["agent_id"])  # tenant-scoped existence
        if envelope.get("idempotency_key"):
            existing = self._one(
                "SELECT payload_json FROM events WHERE organization_id=? AND idempotency_key=?",
                (org_id, envelope["idempotency_key"]))
            if existing:
                return json.loads(existing["payload_json"]), True
        self.check_event_quota(org_id)
        try:
            event = self._record_event(org_id, envelope, actor)
        except sqlite3.IntegrityError:
            existing = self._one(
                "SELECT payload_json FROM events WHERE organization_id=? AND idempotency_key=?",
                (org_id, envelope.get("idempotency_key")))
            if existing:
                return json.loads(existing["payload_json"]), True
            raise
        self.audit(org_id, actor, "event.submitted", "event", event["event_id"],
                   {"event_type": event["event_type"]})
        return event, False

    def list_events(self, org_id, event_type=None, agent_id=None, limit=50, offset=0):
        sql = "SELECT payload_json FROM events WHERE organization_id=?"
        params = [org_id]
        if event_type:
            sql += " AND event_type=?"
            params.append(event_type)
        if agent_id:
            sql += " AND agent_id=?"
            params.append(agent_id)
        total = self._one(
            sql.replace("SELECT payload_json", "SELECT COUNT(*) AS c"), params)["c"]
        rows = self._all(sql + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                         params + [limit, offset])
        return [json.loads(r["payload_json"]) for r in rows], total

    def get_event(self, org_id, event_id):
        row = self._one(
            "SELECT payload_json FROM events WHERE id=? AND organization_id=?",
            (event_id, org_id))
        if not row:
            raise StoreError("not_found", "Event not found", 404)
        return json.loads(row["payload_json"])

    # -- feedback --------------------------------------------------------------
    def create_feedback(self, org_id, data, actor):
        self.get_agent(org_id, data["agent_id"])
        self.check_event_quota(org_id)
        kind = data["kind"]
        event_type = {"approval": "agent.feedback.approved",
                      "rejection": "agent.feedback.rejected"}.get(
                          kind, "agent.feedback.recorded")
        event = self._record_event(org_id, {
            "event_type": event_type, "agent_id": data["agent_id"],
            "task_id": data.get("task_id"),
            "feedback": {"kind": kind, "category": data.get("category", ""),
                         "message": data.get("message", ""),
                         "score": data.get("score")},
        }, actor)
        record = {"id": protocol.new_id(), "organization_id": org_id,
                  "agent_id": data["agent_id"], "task_id": data.get("task_id"),
                  "kind": kind, "category": data.get("category", ""),
                  "message": data.get("message", ""), "score": data.get("score"),
                  "actor": actor, "event_id": event["event_id"],
                  "created_at": protocol.utcnow_iso()}
        self._write(
            "INSERT INTO feedback(id,organization_id,agent_id,task_id,kind,category,"
            "message,score,actor,event_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (record["id"], org_id, record["agent_id"], record["task_id"], kind,
             record["category"], record["message"], record["score"], actor,
             record["event_id"], record["created_at"]))
        self.audit(org_id, actor, "feedback.recorded", "feedback", record["id"],
                   {"kind": kind})
        return record

    def list_feedback(self, org_id, agent_id=None, kind=None, limit=50, offset=0):
        sql = "SELECT * FROM feedback WHERE organization_id=?"
        params = [org_id]
        if agent_id:
            sql += " AND agent_id=?"
            params.append(agent_id)
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        total = self._one(sql.replace("SELECT *", "SELECT COUNT(*) AS c"), params)["c"]
        return self._all(sql + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                         params + [limit, offset]), total

    # -- evaluations --------------------------------------------------------------
    @staticmethod
    def weighted_score(criteria):
        """Weighted mean of score/max_score, normalized to 0-100."""
        total_weight = 0.0
        acc = 0.0
        for c in criteria:
            weight = float(c.get("weight", 1))
            max_score = float(c.get("max_score", 10))
            if weight <= 0 or max_score <= 0:
                raise StoreError("invalid_criteria",
                                 "criterion weight and max_score must be positive")
            score = float(c["score"])
            if score < 0 or score > max_score:
                raise StoreError("invalid_criteria",
                                 "criterion score must be within 0..max_score")
            acc += weight * (score / max_score)
            total_weight += weight
        if total_weight == 0:
            raise StoreError("invalid_criteria", "at least one criterion is required")
        return round(100.0 * acc / total_weight, 2)

    def create_evaluation(self, org_id, data, actor):
        self.get_agent(org_id, data["agent_id"])
        self.check_event_quota(org_id)
        score = self.weighted_score(data["criteria"])
        event = self._record_event(org_id, {
            "event_type": "agent.evaluation.completed", "agent_id": data["agent_id"],
            "task_id": data.get("task_id"),
            "evaluation": {"evaluator_type": data["evaluator_type"],
                           "weighted_score": score, "criteria": data["criteria"],
                           "verified": False},
        }, actor)
        record = {"id": protocol.new_id(), "organization_id": org_id,
                  "agent_id": data["agent_id"], "task_id": data.get("task_id"),
                  "evaluator_type": data["evaluator_type"], "criteria": data["criteria"],
                  "weighted_score": score, "notes": data.get("notes", ""),
                  "actor": actor, "event_id": event["event_id"],
                  "created_at": protocol.utcnow_iso(),
                  "verified": False}
        self._write(
            "INSERT INTO evaluations(id,organization_id,agent_id,task_id,evaluator_type,"
            "criteria_json,weighted_score,notes,actor,event_id,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (record["id"], org_id, record["agent_id"], record["task_id"],
             record["evaluator_type"], json.dumps(data["criteria"]), score,
             record["notes"], actor, record["event_id"], record["created_at"]))
        self.audit(org_id, actor, "evaluation.completed", "evaluation", record["id"],
                   {"evaluator_type": record["evaluator_type"], "weighted_score": score})
        return record

    def list_evaluations(self, org_id, agent_id=None, limit=50, offset=0):
        sql = "SELECT * FROM evaluations WHERE organization_id=?"
        params = [org_id]
        if agent_id:
            sql += " AND agent_id=?"
            params.append(agent_id)
        total = self._one(sql.replace("SELECT *", "SELECT COUNT(*) AS c"), params)["c"]
        rows = self._all(sql + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                         params + [limit, offset])
        for r in rows:
            r["criteria"] = json.loads(r.pop("criteria_json"))
            r["verified"] = False  # never present scores as independently verified
        return rows, total

    # -- rewards / recognition ----------------------------------------------------
    def list_rewards(self, org_id):
        builtin = [{**r, "source": "builtin", "organization_id": None}
                   for r in BUILTIN_REWARDS]
        custom = self._all(
            "SELECT id,organization_id,name,art,tags,category,created_at FROM rewards "
            "WHERE organization_id=? ORDER BY created_at", (org_id,))
        for r in custom:
            r["source"] = "custom"
        return builtin + custom

    def get_reward(self, org_id, reward_id):
        for r in self.list_rewards(org_id):
            if r["id"] == reward_id:
                return r
        raise StoreError("not_found", "Reward not found", 404)

    def create_reward(self, org_id, data, actor):
        record = {"id": "custom-" + protocol.new_id(), "organization_id": org_id,
                  "name": data["name"], "art": data["art"],
                  "tags": data.get("tags", ""), "category": data.get("category", "custom"),
                  "source": "custom", "created_at": protocol.utcnow_iso()}
        self._write(
            "INSERT INTO rewards(id,organization_id,name,art,tags,category,created_by,"
            "created_at) VALUES(?,?,?,?,?,?,?,?)",
            (record["id"], org_id, record["name"], record["art"], record["tags"],
             record["category"], actor, record["created_at"]))
        self.audit(org_id, actor, "reward.created", "reward", record["id"])
        return record

    def issue_recognition(self, org_id, data, actor):
        self.get_agent(org_id, data["agent_id"])
        reward = self.get_reward(org_id, data["reward_id"])
        level = data.get("level", "+1")
        if level not in REWARD_LEVELS:
            raise StoreError("invalid_level",
                             "level must be one of %s" % ", ".join(REWARD_LEVELS))
        self.check_event_quota(org_id)
        event = self._record_event(org_id, {
            "event_type": "agent.recognition.issued", "agent_id": data["agent_id"],
            "task_id": data.get("task_id"),
            "recognition": {"reward_id": reward["id"], "reward_name": reward["name"],
                            "level": level, "message": data.get("message", ""),
                            "reason": data.get("reason", "")},
        }, actor)
        record = {"id": protocol.new_id(), "organization_id": org_id,
                  "agent_id": data["agent_id"], "reward_id": reward["id"],
                  "reward_name": reward["name"], "level": level,
                  "message": data.get("message", ""), "reason": data.get("reason", ""),
                  "task_id": data.get("task_id"), "status": "issued",
                  "issued_by": actor, "event_id": event["event_id"],
                  "created_at": protocol.utcnow_iso(), "revoked_at": None,
                  "revoke_reason": None, "ascii": reward["art"]}
        self._write(
            "INSERT INTO recognition(id,organization_id,agent_id,reward_id,reward_name,"
            "level,message,reason,task_id,status,issued_by,event_id,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (record["id"], org_id, record["agent_id"], record["reward_id"],
             record["reward_name"], level, record["message"], record["reason"],
             record["task_id"], "issued", actor, record["event_id"],
             record["created_at"]))
        self.audit(org_id, actor, "recognition.issued", "recognition", record["id"],
                   {"reward_id": reward["id"], "level": level})
        return record

    def list_recognition(self, org_id, agent_id=None, status=None, limit=50, offset=0):
        sql = "SELECT * FROM recognition WHERE organization_id=?"
        params = [org_id]
        if agent_id:
            sql += " AND agent_id=?"
            params.append(agent_id)
        if status:
            sql += " AND status=?"
            params.append(status)
        total = self._one(sql.replace("SELECT *", "SELECT COUNT(*) AS c"), params)["c"]
        return self._all(sql + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                         params + [limit, offset]), total

    def revoke_recognition(self, org_id, recognition_id, reason, actor):
        row = self._one(
            "SELECT * FROM recognition WHERE id=? AND organization_id=?",
            (recognition_id, org_id))
        if not row:
            raise StoreError("not_found", "Recognition not found", 404)
        if row["status"] == "revoked":
            raise StoreError("already_revoked", "Recognition already revoked", 409)
        self._write(
            "UPDATE recognition SET status='revoked', revoked_at=?, revoke_reason=? "
            "WHERE id=?", (protocol.utcnow_iso(), reason or "", recognition_id))
        self._record_event(org_id, {
            "event_type": "agent.recognition.revoked", "agent_id": row["agent_id"],
            "task_id": row["task_id"],
            "recognition": {"recognition_id": recognition_id, "reason": reason or ""},
        }, actor, count_usage=False)
        self.audit(org_id, actor, "recognition.revoked", "recognition", recognition_id)
        return self._one("SELECT * FROM recognition WHERE id=?", (recognition_id,))

    # -- analytics ------------------------------------------------------------------
    def analytics(self, org_id):
        def count(sql, params=(org_id,)):
            return self._one(sql, params)["c"]
        by_type = {r["event_type"]: r["c"] for r in self._all(
            "SELECT event_type, COUNT(*) AS c FROM events WHERE organization_id=? "
            "GROUP BY event_type", (org_id,))}
        by_kind = {r["kind"]: r["c"] for r in self._all(
            "SELECT kind, COUNT(*) AS c FROM feedback WHERE organization_id=? "
            "GROUP BY kind", (org_id,))}
        by_reward = {r["reward_name"]: r["c"] for r in self._all(
            "SELECT reward_name, COUNT(*) AS c FROM recognition WHERE organization_id=? "
            "AND status='issued' GROUP BY reward_name", (org_id,))}
        avg = self._one(
            "SELECT AVG(weighted_score) AS a FROM evaluations WHERE organization_id=?",
            (org_id,))["a"]
        daily = self._all(
            "SELECT substr(created_at,1,10) AS date, COUNT(*) AS count FROM events "
            "WHERE organization_id=? GROUP BY date ORDER BY date DESC LIMIT 30", (org_id,))
        return {
            "agents_total": count("SELECT COUNT(*) AS c FROM agents WHERE organization_id=?"),
            "events_total": count("SELECT COUNT(*) AS c FROM events WHERE organization_id=?"),
            "events_by_type": by_type,
            "feedback_total": count(
                "SELECT COUNT(*) AS c FROM feedback WHERE organization_id=?"),
            "feedback_by_kind": by_kind,
            "recognition_total": count(
                "SELECT COUNT(*) AS c FROM recognition WHERE organization_id=? "
                "AND status='issued'"),
            "recognition_by_reward": by_reward,
            "evaluations_total": count(
                "SELECT COUNT(*) AS c FROM evaluations WHERE organization_id=?"),
            "average_evaluation_score": round(avg, 2) if avg is not None else None,
            "daily_events": list(reversed(daily)),
        }
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
