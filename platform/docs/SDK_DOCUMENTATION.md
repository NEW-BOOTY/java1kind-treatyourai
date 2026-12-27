<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# SDK Documentation

Official SDKs wrap the `/v1` REST API (see API_REFERENCE.md and `/v1/openapi.json`). All SDKs: bearer auth (session token or `tya_` API key), `X-Organization-Id` scoping, correlation IDs surfaced on errors, pagination helpers, and idempotency-key support for event/recognition creation. Recognition via SDK records a signal only — it grants no privileges and certifies nothing.

## Common behavior

- **Base URL:** configurable; local default `http://127.0.0.1:8765`.
- **Timeouts:** sensible defaults (e.g. 10s connect/read); configurable per client.
- **Retries:** bounded retries with backoff on network errors and `429`/`5xx` for idempotent requests; non-idempotent creates retry only when an idempotency key is supplied (SDKs generate one when asked).
- **Errors:** typed exception/error carrying HTTP status, API `error.code`, `error.message`, and `correlation_id`. Never swallow `429` quota errors silently — surface them to the caller.
- **Versioning:** SDK major version tracks protocol/API major version (v1).

## Python (`sdk/python/`)

Install (local checkout; no PyPI publication claimed):

```bash
cd platform/sdk/python && pip install -e .
```

Usage:

```python
from treatyourai import TreatYourAI

client = TreatYourAI(
    base_url="http://127.0.0.1:8765",
    api_key="tya_...",            # or session token
    organization_id="<org_id>",
    timeout=10,
)

agent = client.agents.create(name="support-agent", description="Support")
client.recognition.issue(
    agent_id=agent["id"],
    reward_id="coffee-doughnut",
    reason="Resolved ticket well",
    idempotency_key="ticket-123-recognition",
)
history = client.agents.history(agent["id"], limit=50, offset=0)
usage = client.usage.get()
```

Errors raise `TreatYourAIError` (with `.status`, `.code`, `.correlation_id`).

## TypeScript (`sdk/typescript/`)

Install (local checkout; no npm publication claimed):

```bash
cd platform/sdk/typescript && npm install && npm run build
```

Usage:

```ts
import { TreatYourAI } from "./src/index.js"; // path per package exports

const client = new TreatYourAI({
  baseUrl: "http://127.0.0.1:8765",
  apiKey: "tya_...",
  organizationId: "<org_id>",
  timeoutMs: 10_000,
});

const agent = await client.agents.create({ name: "support-agent" });
await client.recognition.issue({
  agentId: agent.id,
  rewardId: "coffee-doughnut",
  reason: "Resolved ticket well",
  idempotencyKey: "ticket-123-recognition",
});
const perf = await client.analytics.performance();
```

Errors reject with a typed error carrying `status`, `code`, and `correlationId`. Requires a runtime with `fetch` (Node 18+ / modern browsers); keep API keys server-side, never in browser bundles.

## Java (`sdk/java/`)

**Note: the Java SDK is compile-unverified in the build VM** (no JDK verification in that environment). Treat it as source-provided beta: compile and test it in your own JDK 17+ environment before relying on it, and report/fix any compile issues. No Maven Central publication is claimed.

Build (once verified locally): use the build file in `sdk/java/` (Maven/Gradle as provided) or compile sources directly with `javac`.

Usage sketch (API mirrors the other SDKs):

```java
TreatYourAI client = TreatYourAI.builder()
    .baseUrl("http://127.0.0.1:8765")
    .apiKey("tya_...")
    .organizationId("<org_id>")
    .timeout(Duration.ofSeconds(10))
    .build();

Agent agent = client.agents().create("support-agent", "Support");
client.recognition().issue(agent.id(), "coffee-doughnut",
    "Resolved ticket well", "ticket-123-recognition");
```

Errors throw a typed runtime exception carrying status, code, and correlation ID.

## Security notes for all SDKs

Store API keys in a secret manager/environment, scope one key per integration, rotate on personnel change, and use HTTPS (reverse proxy) for any non-localhost endpoint. Do not log keys or session tokens.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
