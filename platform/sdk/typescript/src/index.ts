// Copyright © 2026 Devin B. Royal. All Rights Reserved.
/**
 * TreatYourAI TypeScript client (fetch-based, no dependencies).
 *
 * TreatYourAI is AI recognition / feedback / evaluation infrastructure.
 * Recognition, feedback, and evaluation are separate concepts. A reward or
 * recognition record never grants privileges, never certifies correctness,
 * and never changes model weights.
 *
 * Status: TECHNICAL_BETA — not production-qualified.
 * A plain-JS ESM runtime twin ships alongside as src/index.js.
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
] as const;

export type EventType = (typeof EVENT_TYPES)[number];
export type JsonObject = Record<string, unknown>;

export interface ListResponse<T = JsonObject> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Criterion {
  name: string;
  score: number;
  maxScore: number;
  weight?: number;
}

export interface ClientOptions {
  /** Default http://127.0.0.1:8765 */
  baseUrl?: string;
  /** Bearer API key or session token. */
  apiKey?: string;
  /** Optional X-Organization-Id scope. */
  organizationId?: string;
  /** Per-request timeout in ms (default 10000), via AbortController. */
  timeoutMs?: number;
  /** Retries on 429/5xx + network errors (default 2). */
  maxRetries?: number;
  /** Injectable fetch (for tests). */
  fetchImpl?: typeof fetch;
}

export class TreatYourAIError extends Error {
  status: number | null;
  code: string | null;
  correlationId: string | null;

  constructor(
    message: string,
    opts: {
      status?: number | null;
      code?: string | null;
      correlationId?: string | null;
    } = {},
  ) {
    super(message);
    this.name = "TreatYourAIError";
    this.status = opts.status ?? null;
    this.code = opts.code ?? null;
    this.correlationId = opts.correlationId ?? null;
  }
}

function clean(obj: Record<string, unknown>): JsonObject {
  const out: JsonObject = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v !== undefined && v !== null) out[k] = v;
  }
  return out;
}

const sleep = (ms: number): Promise<void> =>
  new Promise((resolve) => setTimeout(resolve, ms));

interface RequestOptions {
  body?: JsonObject;
  params?: Record<string, unknown>;
  headers?: Record<string, string>;
}

export class TreatYourAIClient {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly organizationId: string | null;
  private readonly timeoutMs: number;
  private readonly maxRetries: number;
  private readonly fetchImpl: typeof fetch;

  constructor(options: ClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "http://127.0.0.1:8765").replace(/\/+$/, "");
    this.apiKey = options.apiKey ?? "";
    this.organizationId = options.organizationId ?? null;
    this.timeoutMs = options.timeoutMs ?? 10000;
    this.maxRetries = Math.max(0, options.maxRetries ?? 2);
    const impl = options.fetchImpl ?? globalThis.fetch;
    if (typeof impl !== "function") {
      throw new TreatYourAIError("No fetch implementation available", {
        code: "no_fetch",
      });
    }
    this.fetchImpl = impl;
  }

  private retryDelayMs(attempt: number, headers: Headers | null): number {
    let delay = 500 * 2 ** attempt;
    const retryAfter = headers?.get("Retry-After");
    if (retryAfter != null) {
      const seconds = Number(retryAfter);
      if (Number.isFinite(seconds)) {
        delay = Math.min(Math.max(seconds, 0), 30) * 1000;
      }
    }
    return delay;
  }

  private async request<T = JsonObject>(
    method: string,
    path: string,
    opts: RequestOptions = {},
  ): Promise<T> {
    let url = this.baseUrl + path;
    if (opts.params) {
      const qs = new URLSearchParams();
      for (const [k, v] of Object.entries(clean(opts.params))) {
        qs.set(k, String(v));
      }
      const s = qs.toString();
      if (s) url += "?" + s;
    }
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...(opts.headers ?? {}),
    };
    if (opts.body !== undefined) headers["Content-Type"] = "application/json";
    if (this.apiKey) headers["Authorization"] = `Bearer ${this.apiKey}`;
    if (this.organizationId) headers["X-Organization-Id"] = this.organizationId;

    let lastError: TreatYourAIError | null = null;
    for (let attempt = 0; attempt <= this.maxRetries; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), this.timeoutMs);
      try {
        const res = await this.fetchImpl(url, {
          method,
          headers,
          body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
          signal: controller.signal,
        });
        const text = await res.text();
        let parsed: JsonObject | null = null;
        if (text) {
          try {
            parsed = JSON.parse(text) as JsonObject;
          } catch {
            parsed = null;
          }
        }
        if (res.ok) return (parsed ?? {}) as T;
        const errObj = (parsed?.["error"] ?? null) as JsonObject | null;
        const error = new TreatYourAIError(
          (errObj?.["message"] as string) ?? (text || `HTTP ${res.status}`),
          {
            status: res.status,
            code: (errObj?.["code"] as string) ?? null,
            correlationId: (parsed?.["correlation_id"] as string) ?? null,
          },
        );
        if ((res.status === 429 || res.status >= 500) && attempt < this.maxRetries) {
          lastError = error;
          await sleep(this.retryDelayMs(attempt, res.headers));
          continue;
        }
        throw error;
      } catch (err) {
        if (err instanceof TreatYourAIError) throw err;
        const timedOut = err instanceof Error && err.name === "AbortError";
        lastError = new TreatYourAIError(
          timedOut
            ? `Request timed out after ${this.timeoutMs}ms`
            : `Network error contacting TreatYourAI API: ${
                err instanceof Error ? err.message : String(err)
              }`,
          { code: timedOut ? "timeout" : "network_error" },
        );
        if (attempt < this.maxRetries) {
          await sleep(this.retryDelayMs(attempt, null));
          continue;
        }
        throw lastError;
      } finally {
        clearTimeout(timer);
      }
    }
    throw lastError ?? new TreatYourAIError("Request failed", { code: "unknown" });
  }

  health(): Promise<JsonObject> {
    return this.request("GET", "/health");
  }

  registerAgent(input: {
    name: string;
    description?: string;
    model?: string;
    provider?: string;
    metadata?: JsonObject;
  }): Promise<JsonObject> {
    return this.request("POST", "/v1/agents", { body: clean({ ...input }) });
  }

  listAgents(
    input: { limit?: number; offset?: number } = {},
  ): Promise<ListResponse> {
    return this.request("GET", "/v1/agents", { params: { ...input } });
  }

  getAgent(agentId: string): Promise<JsonObject> {
    return this.request("GET", `/v1/agents/${encodeURIComponent(agentId)}`);
  }

  updateAgent(agentId: string, fields: JsonObject = {}): Promise<JsonObject> {
    return this.request("PATCH", `/v1/agents/${encodeURIComponent(agentId)}`, {
      body: clean(fields),
    });
  }

  agentHistory(
    agentId: string,
    input: { limit?: number; offset?: number } = {},
  ): Promise<ListResponse> {
    return this.request(
      "GET",
      `/v1/agents/${encodeURIComponent(agentId)}/history`,
      { params: { ...input } },
    );
  }

  submitEvent(input: {
    eventType: EventType | string;
    agentId?: string;
    taskId?: string;
    feedback?: JsonObject;
    recognition?: JsonObject;
    evaluation?: JsonObject;
    metadata?: JsonObject;
    idempotencyKey?: string;
  }): Promise<JsonObject> {
    return this.request("POST", "/v1/events", {
      body: clean({
        event_type: input.eventType,
        agent_id: input.agentId,
        task_id: input.taskId,
        feedback: input.feedback,
        recognition: input.recognition,
        evaluation: input.evaluation,
        metadata: input.metadata,
        idempotency_key: input.idempotencyKey,
      }),
      headers: input.idempotencyKey
        ? { "Idempotency-Key": input.idempotencyKey }
        : undefined,
    });
  }

  listEvents(
    input: {
      agentId?: string;
      eventType?: string;
      limit?: number;
      offset?: number;
    } = {},
  ): Promise<ListResponse> {
    return this.request("GET", "/v1/events", {
      params: {
        agent_id: input.agentId,
        event_type: input.eventType,
        limit: input.limit,
        offset: input.offset,
      },
    });
  }

  getEvent(eventId: string): Promise<JsonObject> {
    return this.request("GET", `/v1/events/${encodeURIComponent(eventId)}`);
  }

  submitFeedback(input: {
    agentId: string;
    taskId?: string;
    kind?: string;
    category?: string;
    message?: string;
    score?: number;
  }): Promise<JsonObject> {
    return this.request("POST", "/v1/feedback", {
      body: clean({
        agent_id: input.agentId,
        task_id: input.taskId,
        kind: input.kind,
        category: input.category,
        message: input.message,
        score: input.score,
      }),
    });
  }

  listFeedback(
    input: { agentId?: string; limit?: number; offset?: number } = {},
  ): Promise<ListResponse> {
    return this.request("GET", "/v1/feedback", {
      params: { agent_id: input.agentId, limit: input.limit, offset: input.offset },
    });
  }

  submitEvaluation(input: {
    agentId: string;
    taskId?: string;
    evaluatorType?: string;
    criteria: Criterion[];
    notes?: string;
  }): Promise<JsonObject> {
    const criteria = input.criteria.map((c) =>
      clean({ name: c.name, score: c.score, max_score: c.maxScore, weight: c.weight }),
    );
    return this.request("POST", "/v1/evaluations", {
      body: clean({
        agent_id: input.agentId,
        task_id: input.taskId,
        evaluator_type: input.evaluatorType,
        criteria,
        notes: input.notes,
      }),
    });
  }

  listEvaluations(
    input: { agentId?: string; limit?: number; offset?: number } = {},
  ): Promise<ListResponse> {
    return this.request("GET", "/v1/evaluations", {
      params: { agent_id: input.agentId, limit: input.limit, offset: input.offset },
    });
  }

  listRewards(
    input: { limit?: number; offset?: number } = {},
  ): Promise<ListResponse> {
    return this.request("GET", "/v1/rewards", { params: { ...input } });
  }

  /** Recognition is a labeled signal only: no privileges, no certification. */
  issueRecognition(input: {
    agentId: string;
    rewardId?: string;
    level?: string;
    message?: string;
    reason?: string;
    taskId?: string;
  }): Promise<JsonObject> {
    return this.request("POST", "/v1/recognition", {
      body: clean({
        agent_id: input.agentId,
        reward_id: input.rewardId,
        level: input.level,
        message: input.message,
        reason: input.reason,
        task_id: input.taskId,
      }),
    });
  }

  listRecognition(
    input: { agentId?: string; limit?: number; offset?: number } = {},
  ): Promise<ListResponse> {
    return this.request("GET", "/v1/recognition", {
      params: { agent_id: input.agentId, limit: input.limit, offset: input.offset },
    });
  }

  analytics(input: { agentId?: string } = {}): Promise<JsonObject> {
    return this.request("GET", "/v1/analytics/performance", {
      params: { agent_id: input.agentId },
    });
  }
}

export default TreatYourAIClient;

// Copyright © 2026 Devin B. Royal. All Rights Reserved.
