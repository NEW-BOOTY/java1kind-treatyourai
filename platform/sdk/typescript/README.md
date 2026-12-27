<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# TreatYourAI TypeScript / JavaScript SDK

Package `@java1kind/treatyourai` — client for TreatYourAI by Devin B.
Royal / JAVA1KIND, AI recognition, feedback, and evaluation
infrastructure.

**Honest framing:** recognition, feedback, and evaluation are separate
concepts. A reward or recognition record is a labeled signal only: it
never grants privileges, never certifies correctness, and never changes
model weights.

**Status:** TECHNICAL_BETA — not production-qualified. No dependencies;
uses global `fetch` (Node 18+ / modern browsers).

## Layout

- `src/index.ts` — typed TypeScript source.
- `src/index.js` — plain-JS ESM runtime twin mirroring the TS API, so the
  SDK runs with no build step. Keep the two in sync when editing.
- `test/client.test.mjs` — `node:test` suite against a local stub server.

## Usage

```js
import { TreatYourAIClient, TreatYourAIError } from "@java1kind/treatyourai";

const client = new TreatYourAIClient({
  baseUrl: "http://127.0.0.1:8765", // default
  apiKey: "YOUR_API_KEY",           // Bearer API key or session token
  organizationId: undefined,        // optional X-Organization-Id scope
  timeoutMs: 10000,                 // AbortController timeout
  maxRetries: 2,                    // retries on 429/5xx + network errors
});

console.log(await client.health());

const agent = await client.registerAgent({
  name: "Support Agent", description: "Tier-1 support",
  model: "model-x", provider: "provider-y", metadata: { team: "support" },
});

await client.submitEvent({
  eventType: "agent.task.completed", agentId: agent.id, taskId: "tsk_1",
  idempotencyKey: "unique-key-per-event",
});

await client.submitFeedback({
  agentId: agent.id, kind: "positive", category: "accuracy",
  message: "Resolved correctly", score: 5, taskId: "tsk_1",
});

await client.submitEvaluation({
  agentId: agent.id, evaluatorType: "human", taskId: "tsk_1",
  criteria: [{ name: "accuracy", score: 9, maxScore: 10, weight: 1 }],
});

const rewards = await client.listRewards();
await client.issueRecognition({
  agentId: agent.id, rewardId: rewards.items[0].id, level: "gold",
  message: "Great work", reason: "Consistently accurate resolutions",
});

console.log(await client.agentHistory(agent.id));
console.log(await client.analytics({ agentId: agent.id }));
```

Errors throw `TreatYourAIError` with `.status`, `.code`, `.message`, and
`.correlationId`, mapped from `{error: {code, message}, correlation_id}`.
List endpoints return `{items, total, limit, offset}`. Retries use
exponential backoff and respect a numeric `Retry-After` header.

Methods: `health`, `registerAgent`, `listAgents`, `getAgent`,
`updateAgent`, `agentHistory`, `submitEvent`, `listEvents`, `getEvent`,
`submitFeedback`, `listFeedback`, `submitEvaluation`, `listEvaluations`,
`listRewards`, `issueRecognition`, `listRecognition`, `analytics`.
Event types are exported as `EVENT_TYPES`.

## TypeScript compile step

TypeScript is **not** bundled and `tsc` is not required to use the SDK
(the JS twin is the runtime entry point). To type-check or emit
declarations with your own toolchain:

```bash
npm install --save-dev typescript   # in your project, if not present
npx tsc -p tsconfig.json            # emits dist/ with declarations
```

## Tests (offline, stub server)

```bash
node --test
```

<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
