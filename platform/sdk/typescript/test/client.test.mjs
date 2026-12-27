// Copyright © 2026 Devin B. Royal. All Rights Reserved.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { after, before, test } from "node:test";

import { TreatYourAIClient, TreatYourAIError } from "../src/index.js";

let server;
let client;
let requests = [];
let flakyCount = 0;

function reply(res, status, payload, headers = {}) {
  const body = JSON.stringify(payload);
  res.writeHead(status, { "Content-Type": "application/json", ...headers });
  res.end(body);
}

before(async () => {
  server = createServer((req, res) => {
    let raw = "";
    req.on("data", (chunk) => (raw += chunk));
    req.on("end", () => {
      const body = raw ? JSON.parse(raw) : null;
      requests.push({ method: req.method, url: req.url, headers: req.headers, body });
      const path = req.url.split("?")[0];
      if (path === "/health") return reply(res, 200, { status: "ok" });
      if (path === "/v1/agents" && req.method === "POST")
        return reply(res, 201, { id: "agt_1", ...body });
      if (path === "/v1/agents" && req.method === "GET")
        return reply(res, 200, { items: [{ id: "agt_1" }], total: 1, limit: 50, offset: 0 });
      if (path === "/v1/agents/agt_1" && req.method === "GET")
        return reply(res, 200, { id: "agt_1", name: "Demo" });
      if (path === "/v1/agents/agt_1" && req.method === "PATCH")
        return reply(res, 200, { id: "agt_1", ...body });
      if (path === "/v1/agents/agt_1/history")
        return reply(res, 200, { items: [], total: 0, limit: 50, offset: 0 });
      if (path === "/v1/events" && req.method === "POST") {
        flakyCount += 1;
        if (flakyCount === 1) {
          return reply(
            res,
            503,
            { error: { code: "unavailable", message: "try again" }, correlation_id: "corr_flaky" },
            { "Retry-After": "0" },
          );
        }
        return reply(res, 201, { id: "evt_1", ...body });
      }
      if (path === "/v1/events" && req.method === "GET")
        return reply(res, 200, { items: [], total: 0, limit: 50, offset: 0 });
      if (path === "/v1/events/evt_1") return reply(res, 200, { id: "evt_1" });
      if (["/v1/feedback", "/v1/evaluations", "/v1/recognition"].includes(path)) {
        if (req.method === "POST") return reply(res, 201, { id: "rec_1", ...body });
        return reply(res, 200, { items: [], total: 0, limit: 50, offset: 0 });
      }
      if (path === "/v1/rewards")
        return reply(res, 200, {
          items: [{ id: "rwd_1", name: "Gold Star" }],
          total: 1, limit: 50, offset: 0,
        });
      if (path === "/v1/analytics/performance")
        return reply(res, 200, { agent_id: "agt_1", events: 3 });
      if (path === "/v1/agents/missing")
        return reply(res, 404, {
          error: { code: "not_found", message: "agent not found" },
          correlation_id: "corr_404",
        });
      return reply(res, 404, {
        error: { code: "not_found", message: "no route" },
        correlation_id: "corr_x",
      });
    });
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address();
  client = new TreatYourAIClient({
    baseUrl: `http://127.0.0.1:${port}`,
    apiKey: "test-key",
    organizationId: "org_1",
    timeoutMs: 5000,
    maxRetries: 2,
  });
});

after(() => server.close());

test.beforeEach(() => {
  requests = [];
  flakyCount = 0;
});

test("health sends auth + org headers", async () => {
  assert.deepEqual(await client.health(), { status: "ok" });
  assert.equal(requests.at(-1).headers.authorization, "Bearer test-key");
  assert.equal(requests.at(-1).headers["x-organization-id"], "org_1");
});

test("agent CRUD + history", async () => {
  const agent = await client.registerAgent({
    name: "Demo", description: "d", model: "m1", provider: "p1",
    metadata: { team: "qa" },
  });
  assert.equal(agent.id, "agt_1");
  assert.deepEqual(requests.at(-1).body.metadata, { team: "qa" });
  assert.equal((await client.listAgents({ limit: 10 })).total, 1);
  assert.match(requests.at(-1).url, /limit=10/);
  assert.equal((await client.getAgent("agt_1")).name, "Demo");
  assert.equal(
    (await client.updateAgent("agt_1", { description: "new" })).description,
    "new",
  );
  assert.equal((await client.agentHistory("agt_1")).total, 0);
});

test("submitEvent retries 503 and sends idempotency key", async () => {
  const event = await client.submitEvent({
    eventType: "agent.task.completed",
    agentId: "agt_1",
    taskId: "tsk_1",
    idempotencyKey: "idem-123",
  });
  assert.equal(event.id, "evt_1");
  assert.equal(flakyCount, 2);
  assert.equal(requests.at(-1).headers["idempotency-key"], "idem-123");
  assert.equal(requests.at(-1).body.idempotency_key, "idem-123");
  assert.equal((await client.listEvents({ agentId: "agt_1" })).total, 0);
  assert.equal((await client.getEvent("evt_1")).id, "evt_1");
});

test("feedback, evaluation, recognition, rewards, analytics", async () => {
  const fb = await client.submitFeedback({
    agentId: "agt_1", kind: "positive", category: "accuracy",
    message: "Well done", score: 5, taskId: "tsk_1",
  });
  assert.equal(fb.score, 5);
  assert.equal((await client.listFeedback({ agentId: "agt_1" })).total, 0);

  const ev = await client.submitEvaluation({
    agentId: "agt_1",
    criteria: [{ name: "accuracy", score: 9, maxScore: 10, weight: 1 }],
    evaluatorType: "human",
    notes: "solid",
  });
  assert.equal(ev.criteria[0].max_score, 10);
  assert.equal((await client.listEvaluations()).total, 0);

  assert.equal((await client.listRewards()).items[0].id, "rwd_1");
  const rec = await client.issueRecognition({
    agentId: "agt_1", rewardId: "rwd_1", level: "gold",
    message: "Great work", reason: "task completed well",
  });
  assert.equal(rec.level, "gold");
  assert.equal((await client.listRecognition()).total, 0);
  assert.equal((await client.analytics({ agentId: "agt_1" })).events, 3);
});

test("error mapping", async () => {
  await assert.rejects(client.getAgent("missing"), (err) => {
    assert.ok(err instanceof TreatYourAIError);
    assert.equal(err.status, 404);
    assert.equal(err.code, "not_found");
    assert.equal(err.message, "agent not found");
    assert.equal(err.correlationId, "corr_404");
    return true;
  });
});

test("network error exhausts retries", async () => {
  const dead = new TreatYourAIClient({
    baseUrl: "http://127.0.0.1:1", apiKey: "k", timeoutMs: 1000, maxRetries: 0,
  });
  await assert.rejects(dead.health(), (err) => {
    assert.equal(err.code, "network_error");
    return true;
  });
});

// Copyright © 2026 Devin B. Royal. All Rights Reserved.
