// Copyright © 2026 Devin B. Royal. All Rights Reserved.
/**
 * TreatYourAI JavaScript client (plain ESM runtime twin of src/index.ts).
 *
 * TreatYourAI is AI recognition / feedback / evaluation infrastructure.
 * Recognition, feedback, and evaluation are separate concepts. A reward or
 * recognition record never grants privileges, never certifies correctness,
 * and never changes model weights.
 *
 * Status: TECHNICAL_BETA — not production-qualified. No dependencies;
 * uses the global fetch available in Node 18+ and modern browsers.
 */

export const EVENT_TYPES = [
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
];

export class TreatYourAIError extends Error {
  constructor(message, { status = null, code = null, correlationId = null } = {}) {
    super(message);
    this.name = "TreatYourAIError";
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
  }
}

function clean(obj) {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v !== undefined && v !== null) out[k] = v;
  }
  return out;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export class TreatYourAIClient {
  /**
   * @param {object} [options]
   * @param {string} [options.baseUrl] default http://127.0.0.1:8765
   * @param {string} [options.apiKey] Bearer API key or session token
   * @param {string} [options.organizationId] optional X-Organization-Id
   * @param {number} [options.timeoutMs] per-request timeout (default 10000)
   * @param {number} [options.maxRetries] retries on 429/5xx + network (default 2)
   * @param {Function} [options.fetchImpl] injectable fetch (for tests)
   */
  constructor(options = {}) {
    this.baseUrl = (options.baseUrl ?? "http://127.0.0.1:8765").replace(/\/+$/, "");
    this.apiKey = options.apiKey ?? "";
    this.organizationId = options.organizationId ?? null;
    this.timeoutMs = options.timeoutMs ?? 10000;
    this.maxRetries = Math.max(0, options.maxRetries ?? 2);
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch;
    if (typeof this.fetchImpl !== "function") {
      throw new TreatYourAIError("No fetch implementation available", {
        code: "no_fetch",
      });
    }
  }

  async #request(method, path, { body, params, headers: extra } = {}) {
    let url = this.baseUrl + path;
    if (params) {
      const qs = new URLSearchParams();
      for (const [k, v] of Object.entries(clean(params))) qs.set(k, String(v));
      const s = qs.toString();
      if (s) url += "?" + s;
    }
    const headers = { Accept: "application/json", ...(extra ?? {}) };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (this.apiKey) headers["Authorization"] = `Bearer ${this.apiKey}`;
    if (this.organizationId) headers["X-Organization-Id"] = this.organizationId;

    let lastError = null;
    for (let attempt = 0; attempt <= this.maxRetries; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), this.timeoutMs);
      try {
        const res = await this.fetchImpl(url, {
          method,
          headers,
          body: body !== undefined ? JSON.stringify(body) : undefined,
          signal: controller.signal,
        });
        const text = await res.text();
        let parsed = null;
        if (text) {
          try {
            parsed = JSON.parse(text);
          } catch {
            parsed = null;
          }
        }
        if (res.ok) return parsed ?? {};
        const error = new TreatYourAIError(
          parsed?.error?.message ?? (text || `HTTP ${res.status}`),
          {
            status: res.status,
            code: parsed?.error?.code ?? null,
            correlationId: parsed?.correlation_id ?? null,
          },
        );
        if ((res.status === 429 || res.status >= 500) && attempt < this.maxRetries) {
          lastError = error;
          await sleep(this.#retryDelayMs(attempt, res.headers));
          continue;
        }
        throw error;
      } catch (err) {
        if (err instanceof TreatYourAIError) throw err;
        const timedOut = err && err.name === "AbortError";
        lastError = new TreatYourAIError(
          timedOut
            ? `Request timed out after ${this.timeoutMs}ms`
            : `Network error contacting TreatYourAI API: ${err?.message ?? err}`,
          { code: timedOut ? "timeout" : "network_error" },
        );
        if (attempt < this.maxRetries) {
          await sleep(this.#retryDelayMs(attempt, null));
          continue;
        }
        throw lastError;
      } finally {
        clearTimeout(timer);
      }
    }
    throw lastError ?? new TreatYourAIError("Request failed", { code: "unknown" });
  }

  #retryDelayMs(attempt, headers) {
    let delay = 500 * 2 ** attempt;
    const retryAfter = headers?.get?.("Retry-After");
    if (retryAfter != null) {
      const seconds = Number(retryAfter);
      if (Number.isFinite(seconds)) {
        delay = Math.min(Math.max(seconds, 0), 30) * 1000;
      }
    }
    return delay;
  }

  health() {
    return this.#request("GET", "/health");
  }

  registerAgent({ name, description, model, provider, metadata } = {}) {
    return this.#request("POST", "/v1/agents", {
      body: clean({ name, description, model, provider, metadata }),
    });
  }

  listAgents({ limit, offset } = {}) {
    return this.#request("GET", "/v1/agents", { params: { limit, offset } });
  }

  getAgent(agentId) {
    return this.#request("GET", `/v1/agents/${encodeURIComponent(agentId)}`);
  }

  updateAgent(agentId, fields = {}) {
    return this.#request("PATCH", `/v1/agents/${encodeURIComponent(agentId)}`, {
      body: clean(fields),
    });
  }

  agentHistory(agentId, { limit, offset } = {}) {
    return this.#request(
      "GET",
      `/v1/agents/${encodeURIComponent(agentId)}/history`,
      { params: { limit, offset } },
    );
  }

  submitEvent({
    eventType,
    agentId,
    taskId,
    feedback,
    recognition,
    evaluation,
    metadata,
    idempotencyKey,
  } = {}) {
    return this.#request("POST", "/v1/events", {
      body: clean({
        event_type: eventType,
        agent_id: agentId,
        task_id: taskId,
        feedback,
        recognition,
        evaluation,
        metadata,
        idempotency_key: idempotencyKey,
      }),
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
    });
  }

  listEvents({ agentId, eventType, limit, offset } = {}) {
    return this.#request("GET", "/v1/events", {
      params: { agent_id: agentId, event_type: eventType, limit, offset },
    });
  }

  getEvent(eventId) {
    return this.#request("GET", `/v1/events/${encodeURIComponent(eventId)}`);
  }

  submitFeedback({ agentId, taskId, kind, category, message, score } = {}) {
    return this.#request("POST", "/v1/feedback", {
      body: clean({
        agent_id: agentId,
        task_id: taskId,
        kind,
        category,
        message,
        score,
      }),
    });
  }

  listFeedback({ agentId, limit, offset } = {}) {
    return this.#request("GET", "/v1/feedback", {
      params: { agent_id: agentId, limit, offset },
    });
  }

  submitEvaluation({ agentId, taskId, evaluatorType, criteria, notes } = {}) {
    const normalized = (criteria ?? []).map((c) =>
      clean({
        name: c.name,
        score: c.score,
        max_score: c.maxScore ?? c.max_score,
        weight: c.weight,
      }),
    );
    return this.#request("POST", "/v1/evaluations", {
      body: clean({
        agent_id: agentId,
        task_id: taskId,
        evaluator_type: evaluatorType,
        criteria: normalized,
        notes,
      }),
    });
  }

  listEvaluations({ agentId, limit, offset } = {}) {
    return this.#request("GET", "/v1/evaluations", {
      params: { agent_id: agentId, limit, offset },
    });
  }

  listRewards({ limit, offset } = {}) {
    return this.#request("GET", "/v1/rewards", { params: { limit, offset } });
  }

  /** Recognition is a labeled signal only: no privileges, no certification. */
  issueRecognition({ agentId, rewardId, level, message, reason, taskId } = {}) {
    return this.#request("POST", "/v1/recognition", {
      body: clean({
        agent_id: agentId,
        reward_id: rewardId,
        level,
        message,
        reason,
        task_id: taskId,
      }),
    });
  }

  listRecognition({ agentId, limit, offset } = {}) {
    return this.#request("GET", "/v1/recognition", {
      params: { agent_id: agentId, limit, offset },
    });
  }

  analytics({ agentId } = {}) {
    return this.#request("GET", "/v1/analytics/performance", {
      params: { agent_id: agentId },
    });
  }
}

export default TreatYourAIClient;

// Copyright © 2026 Devin B. Royal. All Rights Reserved.
