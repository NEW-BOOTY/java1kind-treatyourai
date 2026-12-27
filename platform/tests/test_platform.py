# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""TreatYourAI platform test suite (stdlib unittest, fully offline).

Spins the real HTTP server on an ephemeral port against a temp SQLite DB.
Covers auth, RBAC, tenant isolation, idempotency, malformed events, rate
limits, quotas, audit-chain verification + tamper detection, recognition
issue/revoke, evaluation scoring, analytics, API keys, backup/restore.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

PLATFORM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PLATFORM_DIR)

from app.config import Config
from app.http_api import serve
from app.protocol import validate_event, ValidationError
from app.store import Store


def http(method, url, body=None, token=None, headers=None):
    req = urllib.request.Request(url, method=method)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, data=data, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


class PlatformTestCase(unittest.TestCase):
    rate_limit = 10000
    auth_rate_limit = 10000

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="tya-test-")
        config = Config(host="127.0.0.1", port=0,
                        db_path=os.path.join(cls.tmp, "test.db"),
                        pbkdf2_iterations=1000,
                        rate_limit_per_minute=cls.rate_limit,
                        auth_rate_limit_per_minute=cls.auth_rate_limit)
        cls.config = config
        cls.server, cls.api = serve(config)
        cls.port = cls.server.server_address[1]
        cls.base = "http://127.0.0.1:%d" % cls.port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.api.store.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def register(self, email, org="Acme AI"):
        status, body = http("POST", self.base + "/v1/auth/register", {
            "email": email, "password": "correct horse battery",
            "display_name": "Test User", "organization_name": org})
        self.assertEqual(status, 201, body)
        return body

    def make_agent(self, token, name="Agent One"):
        status, body = http("POST", self.base + "/v1/agents",
                            {"name": name, "model": "test-model"}, token=token)
        self.assertEqual(status, 201, body)
        return body


class TestAuthAndOrgs(PlatformTestCase):
    def test_health_and_openapi(self):
        status, body = http("GET", self.base + "/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["maturity"], "TECHNICAL_BETA")
        status, body = http("GET", self.base + "/v1/openapi.json")
        self.assertEqual(status, 200)
        self.assertIn("/v1/agents", body["paths"])
        self.assertIn("/v1/recognition", body["paths"])

    def test_register_login_me_logout(self):
        reg = self.register("owner@example.com")
        token = reg["token"]
        status, me = http("GET", self.base + "/v1/auth/me", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(me["role"], "owner")
        status, login = http("POST", self.base + "/v1/auth/login", {
            "email": "owner@example.com", "password": "correct horse battery"})
        self.assertEqual(status, 200)
        status, bad = http("POST", self.base + "/v1/auth/login", {
            "email": "owner@example.com", "password": "wrong password here"})
        self.assertEqual(status, 401)
        self.assertEqual(bad["error"]["code"], "invalid_credentials")
        http("POST", self.base + "/v1/auth/logout", {}, token=login["token"])
        status, _ = http("GET", self.base + "/v1/auth/me", token=login["token"])
        self.assertEqual(status, 401)

    def test_register_validation(self):
        status, _ = http("POST", self.base + "/v1/auth/register", {
            "email": "not-an-email", "password": "correct horse battery"})
        self.assertEqual(status, 400)
        status, _ = http("POST", self.base + "/v1/auth/register", {
            "email": "short@example.com", "password": "short"})
        self.assertEqual(status, 400)
        self.register("dup@example.com")
        status, body = http("POST", self.base + "/v1/auth/register", {
            "email": "dup@example.com", "password": "correct horse battery"})
        self.assertEqual(status, 409)

    def test_unauthenticated_rejected(self):
        status, body = http("GET", self.base + "/v1/agents")
        self.assertEqual(status, 401)
        self.assertIn("correlation_id", body)


class TestAgentsEventsFeedback(PlatformTestCase):
    def setUp(self):
        self.reg = self.register("a-%s@example.com" % self.id().split(".")[-1])
        self.token = self.reg["token"]
        self.agent = self.make_agent(self.token)

    def test_agent_crud_and_history(self):
        status, body = http("GET", self.base + "/v1/agents", token=self.token)
        self.assertEqual(body["total"], 1)
        status, body = http("PATCH", self.base + "/v1/agents/" + self.agent["id"],
                            {"status": "paused"}, token=self.token)
        self.assertEqual(body["status"], "paused")
        status, _ = http("PATCH", self.base + "/v1/agents/" + self.agent["id"],
                         {"status": "bogus"}, token=self.token)
        self.assertEqual(status, 400)
        status, history = http(
            "GET", self.base + "/v1/agents/%s/history" % self.agent["id"],
            token=self.token)
        types = [e["event_type"] for e in history["items"]]
        self.assertIn("agent.registered", types)

    def test_event_submit_and_idempotency(self):
        payload = {"event_type": "agent.task.completed",
                   "agent_id": self.agent["id"], "task_id": "t-1",
                   "idempotency_key": "key-1"}
        status, first = http("POST", self.base + "/v1/events", payload,
                             token=self.token)
        self.assertEqual(status, 201)
        self.assertFalse(first["idempotent_replay"])
        self.assertEqual(first["tenant_id"], self.reg["organization"]["id"])
        status, replay = http("POST", self.base + "/v1/events", payload,
                              token=self.token)
        self.assertEqual(status, 200)
        self.assertTrue(replay["idempotent_replay"])
        self.assertEqual(replay["event_id"], first["event_id"])
        status, listing = http("GET", self.base + "/v1/events?event_type="
                               "agent.task.completed", token=self.token)
        self.assertEqual(listing["total"], 1)

    def test_malformed_events_rejected(self):
        for payload in (
                {"event_type": "agent.exploded", "agent_id": self.agent["id"]},
                {"event_type": "agent.task.completed"},
                {"spec_version": "2.0", "event_type": "agent.task.completed",
                 "agent_id": self.agent["id"]},
                {"event_type": "agent.task.completed",
                 "agent_id": self.agent["id"], "timestamp": "not-a-date"},
                {"event_type": "agent.feedback.recorded",
                 "agent_id": self.agent["id"], "feedback": {"kind": "meh"}},
        ):
            status, body = http("POST", self.base + "/v1/events", payload,
                                token=self.token)
            self.assertEqual(status, 400, payload)
            self.assertEqual(body["error"]["code"], "validation_error")

    def test_feedback_kinds_map_to_events(self):
        for kind, expected in (("positive", "agent.feedback.recorded"),
                               ("approval", "agent.feedback.approved"),
                               ("rejection", "agent.feedback.rejected")):
            status, fb = http("POST", self.base + "/v1/feedback", {
                "agent_id": self.agent["id"], "kind": kind, "message": "note"},
                token=self.token)
            self.assertEqual(status, 201)
            status, event = http("GET", self.base + "/v1/events/" + fb["event_id"],
                                 token=self.token)
            self.assertEqual(event["event_type"], expected)
        status, _ = http("POST", self.base + "/v1/feedback", {
            "agent_id": self.agent["id"], "kind": "bogus"}, token=self.token)
        self.assertEqual(status, 400)


class TestRecognitionEvaluationAnalytics(PlatformTestCase):
    def setUp(self):
        self.reg = self.register("r-%s@example.com" % self.id().split(".")[-1])
        self.token = self.reg["token"]
        self.agent = self.make_agent(self.token)

    def test_builtin_library_preserved(self):
        status, body = http("GET", self.base + "/v1/rewards?limit=50",
                            token=self.token)
        names = [r["name"] for r in body["items"]]
        self.assertEqual(len([r for r in body["items"]
                              if r["source"] == "builtin"]), 12)
        self.assertEqual(names[0], "Coffee + Doughnut (Flagship)")
        flagship = body["items"][0]
        self.assertIn("COFFEE", flagship["art"])

    def test_recognition_issue_revoke(self):
        status, rec = http("POST", self.base + "/v1/recognition", {
            "agent_id": self.agent["id"], "reward_id": "coffee-doughnut",
            "level": "+10", "message": "Well done", "reason": "Shipped"},
            token=self.token)
        self.assertEqual(status, 201)
        self.assertEqual(rec["status"], "issued")
        self.assertIn("COFFEE", rec["ascii"])
        status, _ = http("POST", self.base + "/v1/recognition", {
            "agent_id": self.agent["id"], "reward_id": "coffee-doughnut",
            "level": "+999"}, token=self.token)
        self.assertEqual(status, 400)
        status, revoked = http(
            "POST", self.base + "/v1/recognition/%s/revoke" % rec["id"],
            {"reason": "issued in error"}, token=self.token)
        self.assertEqual(status, 200)
        self.assertEqual(revoked["status"], "revoked")
        status, _ = http("POST",
                         self.base + "/v1/recognition/%s/revoke" % rec["id"],
                         {}, token=self.token)
        self.assertEqual(status, 409)

    def test_custom_reward(self):
        status, reward = http("POST", self.base + "/v1/rewards", {
            "name": "Golden GPU", "art": "[GPU]", "tags": "gpu"}, token=self.token)
        self.assertEqual(status, 201)
        status, rec = http("POST", self.base + "/v1/recognition", {
            "agent_id": self.agent["id"], "reward_id": reward["id"]},
            token=self.token)
        self.assertEqual(status, 201)
        self.assertEqual(rec["reward_name"], "Golden GPU")

    def test_evaluation_weighted_score(self):
        status, ev = http("POST", self.base + "/v1/evaluations", {
            "agent_id": self.agent["id"], "evaluator_type": "human",
            "criteria": [{"name": "correctness", "score": 9, "max_score": 10,
                          "weight": 2},
                         {"name": "clarity", "score": 8, "max_score": 10,
                          "weight": 1}]}, token=self.token)
        self.assertEqual(status, 201)
        self.assertAlmostEqual(ev["weighted_score"], 86.67, places=2)
        self.assertFalse(ev["verified"])
        status, _ = http("POST", self.base + "/v1/evaluations", {
            "agent_id": self.agent["id"],
            "criteria": [{"name": "x", "score": 11, "max_score": 10}]},
            token=self.token)
        self.assertEqual(status, 400)

    def test_analytics_real_aggregates_and_empty_state(self):
        status, empty = http("GET", self.base + "/v1/analytics/performance",
                             token=self.token)
        self.assertEqual(empty["feedback_total"], 0)
        self.assertIsNone(empty["average_evaluation_score"])
        http("POST", self.base + "/v1/feedback", {
            "agent_id": self.agent["id"], "kind": "positive"}, token=self.token)
        http("POST", self.base + "/v1/recognition", {
            "agent_id": self.agent["id"], "reward_id": "trophy"}, token=self.token)
        status, stats = http("GET", self.base + "/v1/analytics/performance",
                             token=self.token)
        self.assertEqual(stats["agents_total"], 1)
        self.assertEqual(stats["feedback_by_kind"]["positive"], 1)
        self.assertEqual(stats["recognition_by_reward"]["Trophy"], 1)
        self.assertGreaterEqual(stats["events_total"], 3)


class TestTenantIsolationAndRbac(PlatformTestCase):
    def setUp(self):
        suffix = self.id().split(".")[-1]
        self.alice = self.register("alice-%s@example.com" % suffix, "Alice Org")
        self.bob = self.register("bob-%s@example.com" % suffix, "Bob Org")
        self.alice_agent = self.make_agent(self.alice["token"], "Alice Agent")

    def test_cross_tenant_access_fails(self):
        bob = self.bob["token"]
        status, _ = http("GET", self.base + "/v1/agents/" + self.alice_agent["id"],
                         token=bob)
        self.assertEqual(status, 404)
        status, listing = http("GET", self.base + "/v1/agents", token=bob)
        self.assertEqual(listing["total"], 0)
        status, _ = http("POST", self.base + "/v1/events", {
            "event_type": "agent.task.completed",
            "agent_id": self.alice_agent["id"]}, token=bob)
        self.assertEqual(status, 404)
        status, _ = http("POST", self.base + "/v1/recognition", {
            "agent_id": self.alice_agent["id"], "reward_id": "trophy"}, token=bob)
        self.assertEqual(status, 404)
        # Org header spoofing: bob is not a member of alice's org.
        status, _ = http("GET", self.base + "/v1/agents", token=bob, headers={
            "X-Organization-Id": self.alice["organization"]["id"]})
        self.assertEqual(status, 403)

    def test_viewer_role_is_read_only(self):
        org_id = self.alice["organization"]["id"]
        status, _ = http("POST",
                         self.base + "/v1/organizations/%s/members" % org_id,
                         {"email": self.bob["user"]["email"], "role": "viewer"},
                         token=self.alice["token"])
        self.assertEqual(status, 201)
        headers = {"X-Organization-Id": org_id}
        status, listing = http("GET", self.base + "/v1/agents",
                               token=self.bob["token"], headers=headers)
        self.assertEqual(status, 200)
        self.assertEqual(listing["total"], 1)
        status, _ = http("POST", self.base + "/v1/agents", {"name": "Nope"},
                         token=self.bob["token"], headers=headers)
        self.assertEqual(status, 403)
        status, _ = http("POST", self.base + "/v1/api-keys", {"name": "Nope"},
                         token=self.bob["token"], headers=headers)
        self.assertEqual(status, 403)
        status, _ = http("GET", self.base + "/v1/audit",
                         token=self.bob["token"], headers=headers)
        self.assertEqual(status, 403)

    def test_last_owner_protected(self):
        org_id = self.alice["organization"]["id"]
        status, _ = http(
            "PATCH", self.base + "/v1/organizations/%s/members/%s"
            % (org_id, self.alice["user"]["id"]), {"role": "member"},
            token=self.alice["token"])
        self.assertEqual(status, 409)


class TestApiKeysAuditUsage(PlatformTestCase):
    def setUp(self):
        self.reg = self.register("k-%s@example.com" % self.id().split(".")[-1])
        self.token = self.reg["token"]
        self.agent = self.make_agent(self.token)

    def test_api_key_lifecycle(self):
        status, created = http("POST", self.base + "/v1/api-keys",
                               {"name": "ci", "role": "member"}, token=self.token)
        self.assertEqual(status, 201)
        self.assertTrue(created["key"].startswith("tya_"))
        status, listing = http("GET", self.base + "/v1/api-keys", token=self.token)
        self.assertNotIn("key", listing["items"][0])
        self.assertNotIn("key_hash", listing["items"][0])
        status, agents = http("GET", self.base + "/v1/agents",
                              token=created["key"])
        self.assertEqual(status, 200)
        status, rotated = http(
            "POST", self.base + "/v1/api-keys/%s/rotate" % created["id"], {},
            token=self.token)
        self.assertEqual(status, 201)
        status, _ = http("GET", self.base + "/v1/agents", token=created["key"])
        self.assertEqual(status, 401)
        status, _ = http("DELETE",
                         self.base + "/v1/api-keys/" + rotated["id"],
                         token=self.token)
        self.assertEqual(status, 200)
        status, _ = http("GET", self.base + "/v1/agents", token=rotated["key"])
        self.assertEqual(status, 401)

    def test_viewer_api_key_cannot_write(self):
        status, created = http("POST", self.base + "/v1/api-keys",
                               {"name": "ro", "role": "viewer"}, token=self.token)
        status, _ = http("POST", self.base + "/v1/events", {
            "event_type": "agent.task.completed", "agent_id": self.agent["id"]},
            token=created["key"])
        self.assertEqual(status, 403)

    def test_audit_chain_and_tamper_detection(self):
        http("POST", self.base + "/v1/feedback", {
            "agent_id": self.agent["id"], "kind": "positive"}, token=self.token)
        status, verify = http("GET", self.base + "/v1/audit/verify",
                              token=self.token)
        self.assertTrue(verify["valid"])
        self.assertGreater(verify["entries"], 2)
        # Tamper directly in the DB; verification must catch it.
        org_id = self.reg["organization"]["id"]
        db = sqlite3.connect(self.config.db_path)
        db.execute("UPDATE audit_log SET operation='forged' WHERE organization_id=? "
                   "AND seq=2", (org_id,))
        db.commit()
        db.close()
        status, verify = http("GET", self.base + "/v1/audit/verify",
                              token=self.token)
        self.assertFalse(verify["valid"])
        self.assertEqual(verify["first_bad_seq"], 2)

    def test_usage_metering_and_plans(self):
        status, plans = http("GET", self.base + "/v1/plans")
        ids = [p["id"] for p in plans["items"]]
        self.assertEqual(ids, ["community", "developer", "professional",
                               "enterprise"])
        http("POST", self.base + "/v1/events", {
            "event_type": "agent.task.started", "agent_id": self.agent["id"]},
            token=self.token)
        status, usage = http("GET", self.base + "/v1/usage", token=self.token)
        self.assertEqual(usage["plan"], "community")
        self.assertGreaterEqual(usage["events_used"], 1)
        self.assertGreaterEqual(usage["api_requests_used"], 1)
        self.assertEqual(usage["agents_used"], 1)


class TestQuotaEnforcement(unittest.TestCase):
    def test_event_quota(self):
        tmp = tempfile.mkdtemp(prefix="tya-quota-")
        config = Config(host="127.0.0.1", port=0,
                        db_path=os.path.join(tmp, "q.db"), pbkdf2_iterations=1000)
        config.plans["community"]["events_per_month"] = 2
        server, api = serve(config)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:%d" % server.server_address[1]
        try:
            _, reg = http("POST", base + "/v1/auth/register", {
                "email": "quota@example.com", "password": "correct horse battery",
                "organization_name": "Quota Org"})
            token = reg["token"]
            _, agent = http("POST", base + "/v1/agents", {"name": "A"}, token=token)
            for _ in range(2):
                status, _ = http("POST", base + "/v1/events", {
                    "event_type": "agent.task.started", "agent_id": agent["id"]},
                    token=token)
                self.assertEqual(status, 201)
            status, body = http("POST", base + "/v1/events", {
                "event_type": "agent.task.started", "agent_id": agent["id"]},
                token=token)
            self.assertEqual(status, 429)
            self.assertEqual(body["error"]["code"], "quota_exceeded")
        finally:
            server.shutdown()
            server.server_close()
            api.store.close()
            shutil.rmtree(tmp, ignore_errors=True)


class TestRateLimit(PlatformTestCase):
    rate_limit = 5

    def test_rate_limit(self):
        reg = self.register("rl@example.com")
        statuses = []
        for _ in range(8):
            status, _ = http("GET", self.base + "/v1/agents", token=reg["token"])
            statuses.append(status)
        self.assertIn(429, statuses)


class TestProtocolValidator(unittest.TestCase):
    def test_valid_envelope_normalized(self):
        env = validate_event({"event_type": "agent.task.completed",
                              "agent_id": "a1", "unknown_future_field": 1})
        self.assertEqual(env["spec_version"], "1.0")
        self.assertEqual(env["metadata"], {})

    def test_invalid(self):
        with self.assertRaises(ValidationError):
            validate_event({"event_type": "nope", "agent_id": "a"})
        with self.assertRaises(ValidationError):
            validate_event("not a dict")


class TestBackupRestore(unittest.TestCase):
    def test_backup_and_restore_roundtrip(self):
        tmp = tempfile.mkdtemp(prefix="tya-backup-")
        try:
            db_path = os.path.join(tmp, "live.db")
            config = Config(db_path=db_path, pbkdf2_iterations=1000)
            store = Store(config)
            user, org, _ = store.register_user(
                "backup@example.com", "correct horse battery", "B", "Backup Org")
            store.close()
            backup_dir = os.path.join(tmp, "backups")
            out = subprocess.run(
                ["bash", os.path.join(PLATFORM_DIR, "scripts", "backup.sh"),
                 db_path, backup_dir],
                capture_output=True, text=True, check=True)
            backup_file = out.stdout.strip()
            self.assertTrue(os.path.isfile(backup_file))
            # Destroy live DB, restore, verify data returns.
            os.remove(db_path)
            subprocess.run(
                ["bash", os.path.join(PLATFORM_DIR, "scripts", "restore.sh"),
                 backup_file, db_path],
                capture_output=True, text=True, check=True)
            store2 = Store(config)
            orgs = store2.memberships_for_user(user["id"])
            self.assertEqual(orgs[0]["name"], "Backup Org")
            self.assertTrue(store2.verify_audit(org["id"])["valid"])
            store2.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
