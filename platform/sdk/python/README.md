<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# TreatYourAI Python SDK

Client for TreatYourAI by Devin B. Royal / JAVA1KIND — AI recognition,
feedback, and evaluation infrastructure.

**Honest framing:** recognition, feedback, and evaluation are separate
concepts. A reward or recognition record is a labeled signal only: it
never grants privileges, never certifies correctness, and never changes
model weights.

**Status:** TECHNICAL_BETA — not production-qualified. Standard library
only; no dependencies. Python 3.9+.

## Usage

```python
from treatyourai import TreatYourAIClient, TreatYourAIError, Criterion

client = TreatYourAIClient(
    base_url="http://127.0.0.1:8765",   # default
    api_key="YOUR_API_KEY",             # Bearer API key or session token
    organization_id=None,               # optional X-Organization-Id scope
    timeout=10,
    max_retries=2,                      # retries on 429/5xx + network errors
)

print(client.health())

agent = client.register_agent(
    "Support Agent", description="Tier-1 support", model="model-x",
    provider="provider-y", metadata={"team": "support"},
)

client.submit_event(
    "agent.task.completed", agent_id=agent["id"], task_id="tsk_1",
    idempotency_key="unique-key-per-event",
)

client.submit_feedback(
    agent["id"], kind="positive", category="accuracy",
    message="Resolved correctly", score=5, task_id="tsk_1",
)

client.submit_evaluation(
    agent["id"],
    [Criterion(name="accuracy", score=9, max_score=10, weight=1.0)],
    evaluator_type="human", task_id="tsk_1",
)

rewards = client.list_rewards()
client.issue_recognition(
    agent["id"], reward_id=rewards["items"][0]["id"], level="gold",
    message="Great work", reason="Consistently accurate resolutions",
)

print(client.agent_history(agent["id"]))
print(client.analytics(agent_id=agent["id"]))
```

Errors raise `TreatYourAIError` with `.status`, `.code`, `.message`, and
`.correlation_id`, mapped from the API error body
`{error: {code, message}, correlation_id}`. List endpoints return
`{items, total, limit, offset}`.

Methods: `health`, `register_agent`, `list_agents`, `get_agent`,
`update_agent`, `agent_history`, `submit_event`, `list_events`,
`get_event`, `submit_feedback`, `list_feedback`, `submit_evaluation`,
`list_evaluations`, `list_rewards`, `issue_recognition`,
`list_recognition`, `analytics`.

Event types: `agent.registered`, `agent.task.started`,
`agent.task.completed`, `agent.task.failed`, `agent.feedback.recorded`,
`agent.feedback.approved`, `agent.feedback.rejected`,
`agent.evaluation.completed`, `agent.recognition.issued`,
`agent.recognition.revoked` (also exported as `EVENT_TYPES`).

## Tests (offline, stub server)

```bash
python3 -m unittest discover -s tests -v
# or
python3 tests/test_client.py -v
```

<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
