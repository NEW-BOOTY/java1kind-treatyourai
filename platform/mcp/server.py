# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""TreatYourAI MCP-style server (stdio JSON-RPC 2.0, stdlib only).

TreatYourAI by Devin B. Royal / JAVA1KIND is AI recognition, feedback,
and evaluation infrastructure. Recognition, feedback, and evaluation are
separate concepts. A reward or recognition record never grants
privileges, never certifies correctness, and never changes model weights.

Status: TECHNICAL_BETA — not production-qualified.

Configuration via environment:
    TREATYOURAI_BASE_URL  API base URL (default http://127.0.0.1:8765)
    TREATYOURAI_API_KEY   Bearer API key or session token (required for
                          tool calls; the server is API-key scoped)
    TREATYOURAI_ORG_ID    optional X-Organization-Id scope

Protocol: newline-delimited JSON-RPC 2.0 on stdin/stdout. Supports
``initialize``, ``ping``, ``tools/list``, and ``tools/call``. Exactly 7
tools are exposed; there are no admin operations.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Optional

SERVER_NAME = "treatyourai"
SERVER_VERSION = "0.1.0"
PROTOCOL_VERSION = "2024-11-05"

EVENT_TYPES = [
    "agent.registered",
    "agent.task.started",
    "agent.task.completed",
    "agent.task.failed",
    "agent.feedback.recorded",
    "agent.feedback.approved",
    "agent.feedback.rejected",
    "agent.evaluation.completed",
    "agent.recognition.issued",
    "agent.recognition.revoked",
]

BASE_URL = os.environ.get("TREATYOURAI_BASE_URL", "http://127.0.0.1:8765").rstrip("/")
API_KEY = os.environ.get("TREATYOURAI_API_KEY", "")
ORG_ID = os.environ.get("TREATYOURAI_ORG_ID") or None
TIMEOUT = float(os.environ.get("TREATYOURAI_TIMEOUT", "10"))


# ----------------------------------------------------------------------
# REST API access (API-key scoped)
# ----------------------------------------------------------------------

class ApiError(Exception):
    pass


def api_request(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Any:
    url = BASE_URL + path
    if params:
        clean = {k: v for k, v in params.items() if v is not None}
        if clean:
            url += "?" + urllib.parse.urlencode(clean)
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps({k: v for k, v in body.items() if v is not None}).encode(
            "utf-8"
        )
        headers["Content-Type"] = "application/json"
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    if ORG_ID:
        headers["X-Organization-Id"] = ORG_ID
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        raise ApiError(f"TreatYourAI API error (HTTP {exc.code}): {raw}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ApiError(f"Network error contacting TreatYourAI API: {exc}") from None


def _quote(segment: str) -> str:
    return urllib.parse.quote(str(segment), safe="")


# ----------------------------------------------------------------------
# Tool implementations
# ----------------------------------------------------------------------

def tool_register_agent(args: Dict[str, Any]) -> Any:
    return api_request(
        "POST",
        "/v1/agents",
        body={
            "name": args.get("name"),
            "description": args.get("description"),
            "model": args.get("model"),
            "provider": args.get("provider"),
            "metadata": args.get("metadata"),
        },
    )


def tool_submit_agent_event(args: Dict[str, Any]) -> Any:
    return api_request(
        "POST",
        "/v1/events",
        body={
            "event_type": args.get("event_type"),
            "agent_id": args.get("agent_id"),
            "task_id": args.get("task_id"),
            "feedback": args.get("feedback"),
            "recognition": args.get("recognition"),
            "evaluation": args.get("evaluation"),
            "metadata": args.get("metadata"),
            "idempotency_key": args.get("idempotency_key"),
        },
    )


def tool_submit_feedback(args: Dict[str, Any]) -> Any:
    return api_request(
        "POST",
        "/v1/feedback",
        body={
            "agent_id": args.get("agent_id"),
            "task_id": args.get("task_id"),
            "kind": args.get("kind"),
            "category": args.get("category"),
            "message": args.get("message"),
            "score": args.get("score"),
        },
    )


def tool_issue_recognition(args: Dict[str, Any]) -> Any:
    return api_request(
        "POST",
        "/v1/recognition",
        body={
            "agent_id": args.get("agent_id"),
            "reward_id": args.get("reward_id"),
            "level": args.get("level"),
            "message": args.get("message"),
            "reason": args.get("reason"),
            "task_id": args.get("task_id"),
        },
    )


def tool_submit_evaluation(args: Dict[str, Any]) -> Any:
    return api_request(
        "POST",
        "/v1/evaluations",
        body={
            "agent_id": args.get("agent_id"),
            "task_id": args.get("task_id"),
            "evaluator_type": args.get("evaluator_type"),
            "criteria": args.get("criteria"),
            "notes": args.get("notes"),
        },
    )


def tool_retrieve_agent_history(args: Dict[str, Any]) -> Any:
    return api_request(
        "GET",
        f"/v1/agents/{_quote(args.get('agent_id', ''))}/history",
        params={"limit": args.get("limit"), "offset": args.get("offset")},
    )


def tool_retrieve_agent_analytics(args: Dict[str, Any]) -> Any:
    return api_request(
        "GET",
        "/v1/analytics/performance",
        params={"agent_id": args.get("agent_id")},
    )


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "register_agent",
        "description": (
            "Register an AI agent with TreatYourAI so its tasks can receive "
            "feedback, evaluations, and recognition records."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
                "model": {"type": "string"},
                "provider": {"type": "string"},
                "metadata": {"type": "object"},
            },
            "required": ["name"],
        },
        "handler": tool_register_agent,
    },
    {
        "name": "submit_agent_event",
        "description": (
            "Submit a lifecycle event for an agent (e.g. agent.task.started, "
            "agent.task.completed, agent.task.failed)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "event_type": {"type": "string", "enum": EVENT_TYPES},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "feedback": {"type": "object"},
                "recognition": {"type": "object"},
                "evaluation": {"type": "object"},
                "metadata": {"type": "object"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["event_type"],
        },
        "handler": tool_submit_agent_event,
    },
    {
        "name": "submit_feedback",
        "description": (
            "Record labeled feedback about an agent's work. Feedback is "
            "separate from evaluation and recognition."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "kind": {"type": "string"},
                "category": {"type": "string"},
                "message": {"type": "string"},
                "score": {"type": "number"},
            },
            "required": ["agent_id"],
        },
        "handler": tool_submit_feedback,
    },
    {
        "name": "issue_recognition",
        "description": (
            "Issue a recognition record (a labeled positive signal) for an "
            "agent. Recognition grants no privileges, certifies no "
            "correctness, and changes no model weights."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
                "reward_id": {"type": "string"},
                "level": {"type": "string"},
                "message": {"type": "string"},
                "reason": {"type": "string"},
                "task_id": {"type": "string"},
            },
            "required": ["agent_id"],
        },
        "handler": tool_issue_recognition,
    },
    {
        "name": "submit_evaluation",
        "description": (
            "Submit a criteria-based evaluation of an agent's work. "
            "Evaluation is separate from feedback and recognition."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "evaluator_type": {"type": "string"},
                "criteria": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "score": {"type": "number"},
                            "max_score": {"type": "number"},
                            "weight": {"type": "number"},
                        },
                        "required": ["name", "score", "max_score"],
                    },
                },
                "notes": {"type": "string"},
            },
            "required": ["agent_id", "criteria"],
        },
        "handler": tool_submit_evaluation,
    },
    {
        "name": "retrieve_agent_history",
        "description": "Retrieve an agent's recorded history (events/feedback/recognition).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
                "limit": {"type": "integer"},
                "offset": {"type": "integer"},
            },
            "required": ["agent_id"],
        },
        "handler": tool_retrieve_agent_history,
    },
    {
        "name": "retrieve_agent_analytics",
        "description": "Retrieve performance analytics, optionally for one agent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
            },
        },
        "handler": tool_retrieve_agent_analytics,
    },
]

HANDLERS: Dict[str, Callable[[Dict[str, Any]], Any]] = {
    tool["name"]: tool["handler"] for tool in TOOLS
}


# ----------------------------------------------------------------------
# JSON-RPC dispatch
# ----------------------------------------------------------------------

def _result(request_id: Any, result: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def handle(message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}

    # Notifications (no id) get no response.
    if request_id is None:
        return None

    if method == "initialize":
        return _result(
            request_id,
            {
                "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )
    if method == "ping":
        return _result(request_id, {})
    if method == "tools/list":
        return _result(
            request_id,
            {
                "tools": [
                    {
                        "name": tool["name"],
                        "description": tool["description"],
                        "inputSchema": tool["inputSchema"],
                    }
                    for tool in TOOLS
                ]
            },
        )
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return _error(request_id, -32602, f"Unknown tool: {name}")
        try:
            output = handler(arguments)
        except ApiError as exc:
            return _result(
                request_id,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "isError": True,
                },
            )
        return _result(
            request_id,
            {
                "content": [
                    {"type": "text", "text": json.dumps(output, indent=2)}
                ],
                "isError": False,
            },
        )
    return _error(request_id, -32601, f"Method not found: {method}")


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            sys.stdout.write(
                json.dumps(_error(None, -32700, "Parse error")) + "\n"
            )
            sys.stdout.flush()
            continue
        response = handle(message)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Copyright © 2026 Devin B. Royal. All Rights Reserved.
