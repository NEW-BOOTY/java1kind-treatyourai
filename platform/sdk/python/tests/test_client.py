# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Offline tests for the TreatYourAI Python client (stub HTTP server)."""

import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
)

from treatyourai import Criterion, TreatYourAIClient, TreatYourAIError  # noqa: E402

REQUESTS = []
FLAKY = {"count": 0}


class StubHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence
        pass

    def _reply(self, status, payload, extra_headers=None):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        REQUESTS.append(
            {
                "method": method,
                "path": self.path,
                "headers": dict(self.headers),
                "body": json.loads(raw) if raw else None,
            }
        )
        path = self.path.split("?")[0]
        if path == "/health":
            return self._reply(200, {"status": "ok"})
        if path == "/v1/agents" and method == "POST":
            return self._reply(201, {"id": "agt_1", **(REQUESTS[-1]["body"] or {})})
        if path == "/v1/agents" and method == "GET":
            return self._reply(
                200, {"items": [{"id": "agt_1"}], "total": 1, "limit": 50, "offset": 0}
            )
        if path == "/v1/agents/agt_1" and method == "GET":
            return self._reply(200, {"id": "agt_1", "name": "Demo"})
        if path == "/v1/agents/agt_1" and method == "PATCH":
            return self._reply(200, {"id": "agt_1", **(REQUESTS[-1]["body"] or {})})
        if path == "/v1/agents/agt_1/history":
            return self._reply(200, {"items": [], "total": 0, "limit": 50, "offset": 0})
        if path == "/v1/events" and method == "POST":
            FLAKY["count"] += 1
            if FLAKY["count"] == 1:
                return self._reply(
                    503,
                    {"error": {"code": "unavailable", "message": "try again"},
                     "correlation_id": "corr_flaky"},
                    {"Retry-After": "0"},
                )
            return self._reply(201, {"id": "evt_1", **(REQUESTS[-1]["body"] or {})})
        if path == "/v1/events" and method == "GET":
            return self._reply(200, {"items": [], "total": 0, "limit": 50, "offset": 0})
        if path == "/v1/events/evt_1":
            return self._reply(200, {"id": "evt_1"})
        if path in ("/v1/feedback", "/v1/evaluations", "/v1/recognition"):
            if method == "POST":
                return self._reply(201, {"id": "rec_1", **(REQUESTS[-1]["body"] or {})})
            return self._reply(200, {"items": [], "total": 0, "limit": 50, "offset": 0})
        if path == "/v1/rewards":
            return self._reply(
                200,
                {"items": [{"id": "rwd_1", "name": "Gold Star"}],
                 "total": 1, "limit": 50, "offset": 0},
            )
        if path == "/v1/analytics/performance":
            return self._reply(200, {"agent_id": "agt_1", "events": 3})
        if path == "/v1/agents/missing":
            return self._reply(
                404,
                {"error": {"code": "not_found", "message": "agent not found"},
                 "correlation_id": "corr_404"},
            )
        return self._reply(
            404,
            {"error": {"code": "not_found", "message": "no route"},
             "correlation_id": "corr_x"},
        )

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PATCH(self):
        self._handle("PATCH")


class ClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        port = cls.server.server_address[1]
        cls.client = TreatYourAIClient(
            base_url=f"http://127.0.0.1:{port}",
            api_key="test-key",
            organization_id="org_1",
            timeout=5,
            max_retries=2,
        )

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        REQUESTS.clear()
        FLAKY["count"] = 0

    def test_health_and_auth_headers(self):
        self.assertEqual(self.client.health(), {"status": "ok"})
        headers = REQUESTS[-1]["headers"]
        self.assertEqual(headers.get("Authorization"), "Bearer test-key")
        self.assertEqual(headers.get("X-Organization-Id"), "org_1")

    def test_register_list_get_update_history(self):
        agent = self.client.register_agent(
            "Demo", description="d", model="m1", provider="p1",
            metadata={"team": "qa"},
        )
        self.assertEqual(agent["id"], "agt_1")
        self.assertEqual(REQUESTS[-1]["body"]["metadata"], {"team": "qa"})
        self.assertEqual(self.client.list_agents(limit=10)["total"], 1)
        self.assertIn("limit=10", REQUESTS[-1]["path"])
        self.assertEqual(self.client.get_agent("agt_1")["name"], "Demo")
        self.assertEqual(
            self.client.update_agent("agt_1", description="new")["description"],
            "new",
        )
        self.assertEqual(self.client.agent_history("agt_1")["total"], 0)

    def test_submit_event_retries_and_idempotency(self):
        event = self.client.submit_event(
            "agent.task.completed", agent_id="agt_1", task_id="tsk_1",
            idempotency_key="idem-123",
        )
        self.assertEqual(event["id"], "evt_1")
        self.assertEqual(FLAKY["count"], 2)  # 503 then success
        self.assertEqual(REQUESTS[-1]["headers"].get("Idempotency-Key"), "idem-123")
        self.assertEqual(REQUESTS[-1]["body"]["idempotency_key"], "idem-123")
        self.assertEqual(self.client.list_events(agent_id="agt_1")["total"], 0)
        self.assertEqual(self.client.get_event("evt_1")["id"], "evt_1")

    def test_feedback_evaluation_recognition_rewards_analytics(self):
        fb = self.client.submit_feedback(
            "agt_1", kind="positive", category="accuracy",
            message="Well done", score=5, task_id="tsk_1",
        )
        self.assertEqual(fb["score"], 5)
        self.assertEqual(self.client.list_feedback(agent_id="agt_1")["total"], 0)

        ev = self.client.submit_evaluation(
            "agt_1",
            [Criterion(name="accuracy", score=9, max_score=10, weight=1.0)],
            evaluator_type="human",
            notes="solid",
        )
        self.assertEqual(ev["criteria"][0]["max_score"], 10)
        self.assertEqual(self.client.list_evaluations()["total"], 0)

        self.assertEqual(self.client.list_rewards()["items"][0]["id"], "rwd_1")
        rec = self.client.issue_recognition(
            "agt_1", reward_id="rwd_1", level="gold",
            message="Great work", reason="task completed well",
        )
        self.assertEqual(rec["level"], "gold")
        self.assertEqual(self.client.list_recognition()["total"], 0)
        self.assertEqual(self.client.analytics(agent_id="agt_1")["events"], 3)

    def test_error_mapping(self):
        with self.assertRaises(TreatYourAIError) as ctx:
            self.client.get_agent("missing")
        err = ctx.exception
        self.assertEqual(err.status, 404)
        self.assertEqual(err.code, "not_found")
        self.assertEqual(err.message, "agent not found")
        self.assertEqual(err.correlation_id, "corr_404")

    def test_network_error_exhausts_retries(self):
        dead = TreatYourAIClient(
            base_url="http://127.0.0.1:1", api_key="k", timeout=1, max_retries=0
        )
        with self.assertRaises(TreatYourAIError) as ctx:
            dead.health()
        self.assertEqual(ctx.exception.code, "network_error")


if __name__ == "__main__":
    unittest.main()

# Copyright © 2026 Devin B. Royal. All Rights Reserved.
