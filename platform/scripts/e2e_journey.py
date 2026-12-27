# Copyright © 2026 Devin B. Royal. All Rights Reserved.
#!/usr/bin/env python3
"""Scripted end-to-end journey against a running TreatYourAI platform.

Usage: python3 scripts/e2e_journey.py [base_url]
Default base_url: http://127.0.0.1:8765
Registers a fresh organization/user, then exercises API keys, agent
registration, events, feedback, recognition, evaluation, analytics, and
audit verification. Exits non-zero on the first failed step.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"


def call(method, path, body=None, token=None, expect=(200, 201)):
    req = urllib.request.Request(BASE + path, method=method)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, data=data, timeout=10) as resp:
            status, payload = resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        status, payload = exc.code, json.loads(exc.read().decode("utf-8"))
    ok = status in expect
    print("%s %s %s -> %d" % ("PASS" if ok else "FAIL", method, path, status))
    if not ok:
        print(json.dumps(payload, indent=2))
        sys.exit(1)
    return payload


def main():
    stamp = int(time.time())
    health = call("GET", "/health")
    assert health["status"] == "ok"
    reg = call("POST", "/v1/auth/register", {
        "email": "e2e-%d@example.com" % stamp,
        "password": "correct horse battery",
        "display_name": "E2E Operator", "organization_name": "E2E Org"})
    token = reg["token"]
    login = call("POST", "/v1/auth/login", {
        "email": "e2e-%d@example.com" % stamp,
        "password": "correct horse battery"})
    token = login["token"]
    key = call("POST", "/v1/api-keys", {"name": "e2e", "role": "member"},
               token=token)
    api_key = key["key"]
    agent = call("POST", "/v1/agents",
                 {"name": "E2E Agent", "model": "test-model"}, token=api_key)
    call("POST", "/v1/events", {
        "event_type": "agent.task.completed", "agent_id": agent["id"],
        "task_id": "e2e-task", "idempotency_key": "e2e-%d" % stamp},
        token=api_key)
    call("POST", "/v1/feedback", {
        "agent_id": agent["id"], "kind": "approval",
        "message": "Approved in e2e journey"}, token=token)
    recognition = call("POST", "/v1/recognition", {
        "agent_id": agent["id"], "reward_id": "coffee-doughnut",
        "level": "+10", "message": "Well done. You earned this.",
        "reason": "E2E journey"}, token=token)
    assert "COFFEE" in recognition["ascii"]
    evaluation = call("POST", "/v1/evaluations", {
        "agent_id": agent["id"], "evaluator_type": "human",
        "criteria": [{"name": "correctness", "score": 9, "max_score": 10,
                      "weight": 2},
                     {"name": "clarity", "score": 8, "max_score": 10,
                      "weight": 1}]}, token=token)
    assert evaluation["weighted_score"] == 86.67, evaluation
    analytics = call("GET", "/v1/analytics/performance", token=token)
    assert analytics["agents_total"] == 1
    assert analytics["recognition_total"] == 1
    usage = call("GET", "/v1/usage", token=token)
    assert usage["events_used"] >= 3, usage
    verify = call("GET", "/v1/audit/verify", token=token)
    assert verify["valid"], verify
    rewards = call("GET", "/v1/rewards?limit=50", token=token)
    assert rewards["total"] >= 12
    print("E2E JOURNEY: ALL STEPS PASSED")


if __name__ == "__main__":
    main()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
