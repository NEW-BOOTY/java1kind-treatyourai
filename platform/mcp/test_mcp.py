# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Smoke test for the TreatYourAI MCP server against a stub HTTP API."""

import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REQUESTS = []

EXPECTED_TOOLS = [
    "register_agent",
    "submit_agent_event",
    "submit_feedback",
    "issue_recognition",
    "submit_evaluation",
    "retrieve_agent_history",
    "retrieve_agent_analytics",
]


class StubApi(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _handle(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        body = json.loads(raw) if raw else None
        REQUESTS.append(
            {
                "method": method,
                "path": self.path,
                "headers": dict(self.headers),
                "body": body,
            }
        )
        if self.path == "/v1/agents" and method == "POST":
            payload, status = {"id": "agt_1", **(body or {})}, 201
        elif self.path.startswith("/v1/analytics/performance"):
            payload, status = {"agent_id": "agt_1", "events": 3}, 200
        else:
            payload, status = (
                {"error": {"code": "not_found", "message": "no route"},
                 "correlation_id": "corr_x"},
                404,
            )
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


class McpSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = ThreadingHTTPServer(("127.0.0.1", 0), StubApi)
        cls.thread = threading.Thread(target=cls.api.serve_forever, daemon=True)
        cls.thread.start()
        port = cls.api.server_address[1]
        env = dict(os.environ)
        env["TREATYOURAI_BASE_URL"] = f"http://127.0.0.1:{port}"
        env["TREATYOURAI_API_KEY"] = "test-key"
        env["TREATYOURAI_ORG_ID"] = "org_1"
        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "server.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.stdin.close()
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        cls.api.shutdown()

    def rpc(self, message):
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        self.assertTrue(line, "server closed stdout without responding")
        return json.loads(line)

    def test_initialize_tools_list_and_call(self):
        init = self.rpc(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "smoke-test", "version": "0"},
                },
            }
        )
        self.assertEqual(init["id"], 1)
        self.assertEqual(init["result"]["serverInfo"]["name"], "treatyourai")
        self.assertIn("tools", init["result"]["capabilities"])

        # Notification: no response expected; next read must be tools/list.
        self.proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
            + "\n"
        )
        self.proc.stdin.flush()

        listed = self.rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = listed["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], EXPECTED_TOOLS)
        for tool in tools:
            self.assertIn("inputSchema", tool)
            self.assertEqual(tool["inputSchema"]["type"], "object")

        pong = self.rpc({"jsonrpc": "2.0", "id": 3, "method": "ping"})
        self.assertEqual(pong["result"], {})

        called = self.rpc(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "register_agent",
                    "arguments": {"name": "Demo Agent", "model": "m1"},
                },
            }
        )
        self.assertFalse(called["result"]["isError"])
        text = called["result"]["content"][0]["text"]
        self.assertEqual(json.loads(text)["id"], "agt_1")
        # Stub API saw the call, API-key scoped.
        self.assertEqual(REQUESTS[-1]["path"], "/v1/agents")
        self.assertEqual(REQUESTS[-1]["headers"].get("Authorization"), "Bearer test-key")
        self.assertEqual(REQUESTS[-1]["headers"].get("X-Organization-Id"), "org_1")
        self.assertEqual(REQUESTS[-1]["body"]["name"], "Demo Agent")

        analytics = self.rpc(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "retrieve_agent_analytics",
                    "arguments": {"agent_id": "agt_1"},
                },
            }
        )
        self.assertFalse(analytics["result"]["isError"])
        self.assertEqual(
            json.loads(analytics["result"]["content"][0]["text"])["events"], 3
        )

    def test_unknown_tool_is_rpc_error(self):
        resp = self.rpc(
            {
                "jsonrpc": "2.0",
                "id": 99,
                "method": "tools/call",
                "params": {"name": "delete_everything", "arguments": {}},
            }
        )
        self.assertEqual(resp["error"]["code"], -32602)


if __name__ == "__main__":
    unittest.main()

# Copyright © 2026 Devin B. Royal. All Rights Reserved.
