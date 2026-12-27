// Copyright © 2026 Devin B. Royal. All Rights Reserved.
package xyz.java1kind.treatyourai;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/**
 * TreatYourAI Java client (single file, java.net.http, Java 11+).
 *
 * <p>TreatYourAI by Devin B. Royal / JAVA1KIND is AI recognition,
 * feedback, and evaluation infrastructure. Recognition, feedback, and
 * evaluation are separate concepts. A reward or recognition record never
 * grants privileges, never certifies correctness, and never changes model
 * weights.
 *
 * <p>Status: TECHNICAL_BETA — not production-qualified. Methods return the
 * raw JSON response body as a String; parse it with your JSON library of
 * choice. Request bodies are built with a minimal hand-rolled JSON writer
 * (no dependencies).
 */
public final class TreatYourAIClient {

    /** Known event types for {@link #submitEvent}. */
    public static final String[] EVENT_TYPES = {
        "agent.registered",
        "agent.task.started",
        "agent.task.completed",
        "agent.task.failed",
        "agent.feedback.recorded",
        "agent.feedback.approved",
        "agent.feedback.rejected",
        "agent.evaluation.completed",
        "agent.recognition.issued",
        "agent.recognition.revoked"
    };

    /** One evaluation criterion. */
    public static final class Criterion {
        public final String name;
        public final double score;
        public final double maxScore;
        public final Double weight; // nullable

        public Criterion(String name, double score, double maxScore) {
            this(name, score, maxScore, null);
        }

        public Criterion(String name, double score, double maxScore, Double weight) {
            this.name = name;
            this.score = score;
            this.maxScore = maxScore;
            this.weight = weight;
        }

        String toJson() {
            StringBuilder sb = new StringBuilder("{");
            sb.append("\"name\":").append(quote(name));
            sb.append(",\"score\":").append(number(score));
            sb.append(",\"max_score\":").append(number(maxScore));
            if (weight != null) {
                sb.append(",\"weight\":").append(number(weight.doubleValue()));
            }
            return sb.append('}').toString();
        }
    }

    /** API / transport error carrying status and the raw response body. */
    public static final class TreatYourAIException extends IOException {
        private final int status; // 0 for network errors
        private final String responseBody;

        public TreatYourAIException(String message, int status, String responseBody) {
            super(message);
            this.status = status;
            this.responseBody = responseBody;
        }

        public TreatYourAIException(String message, Throwable cause) {
            super(message, cause);
            this.status = 0;
            this.responseBody = null;
        }

        /** HTTP status, or 0 when the request never completed. */
        public int status() {
            return status;
        }

        /** Raw error body, e.g. {"error":{"code":...},"correlation_id":...}. */
        public String responseBody() {
            return responseBody;
        }
    }

    private final String baseUrl;
    private final String apiKey;
    private final String organizationId; // nullable
    private final Duration timeout;
    private final int maxRetries;
    private final HttpClient http;

    public TreatYourAIClient(String apiKey) {
        this("http://127.0.0.1:8765", apiKey, null, Duration.ofSeconds(10), 2);
    }

    /**
     * @param baseUrl        API base URL, e.g. http://127.0.0.1:8765
     * @param apiKey         Bearer API key or session token
     * @param organizationId optional X-Organization-Id scope (nullable)
     * @param timeout        per-request timeout
     * @param maxRetries     retries on HTTP 429/5xx and network errors
     */
    public TreatYourAIClient(String baseUrl, String apiKey, String organizationId,
                             Duration timeout, int maxRetries) {
        this.baseUrl = baseUrl.endsWith("/")
                ? baseUrl.substring(0, baseUrl.length() - 1) : baseUrl;
        this.apiKey = apiKey == null ? "" : apiKey;
        this.organizationId = organizationId;
        this.timeout = timeout == null ? Duration.ofSeconds(10) : timeout;
        this.maxRetries = Math.max(0, maxRetries);
        this.http = HttpClient.newBuilder().connectTimeout(this.timeout).build();
    }

    // ------------------------------------------------------------------
    // API methods (all return raw JSON)
    // ------------------------------------------------------------------

    public String health() throws IOException, InterruptedException {
        return request("GET", "/health", null, null);
    }

    public String registerAgent(String name, String description, String model,
                                String provider, Map<String, Object> metadata)
            throws IOException, InterruptedException {
        return request("POST", "/v1/agents", jsonObject(
                "name", name, "description", description, "model", model,
                "provider", provider, "metadata", metadata), null);
    }

    public String listAgents(Integer limit, Integer offset)
            throws IOException, InterruptedException {
        return request("GET", "/v1/agents" + query("limit", limit, "offset", offset),
                null, null);
    }

    public String getAgent(String agentId) throws IOException, InterruptedException {
        return request("GET", "/v1/agents/" + encodeSegment(agentId), null, null);
    }

    /** fields: any of name/description/model/provider/metadata; nulls omitted. */
    public String updateAgent(String agentId, Map<String, Object> fields)
            throws IOException, InterruptedException {
        return request("PATCH", "/v1/agents/" + encodeSegment(agentId),
                jsonObjectFromMap(fields), null);
    }

    public String agentHistory(String agentId, Integer limit, Integer offset)
            throws IOException, InterruptedException {
        return request("GET", "/v1/agents/" + encodeSegment(agentId) + "/history"
                + query("limit", limit, "offset", offset), null, null);
    }

    /**
     * Submit an event. eventType should be one of {@link #EVENT_TYPES}.
     * A non-null idempotencyKey is sent in the body and as the
     * Idempotency-Key header.
     */
    public String submitEvent(String eventType, String agentId, String taskId,
                              Map<String, Object> feedback,
                              Map<String, Object> recognition,
                              Map<String, Object> evaluation,
                              Map<String, Object> metadata,
                              String idempotencyKey)
            throws IOException, InterruptedException {
        String body = jsonObject(
                "event_type", eventType, "agent_id", agentId, "task_id", taskId,
                "feedback", feedback, "recognition", recognition,
                "evaluation", evaluation, "metadata", metadata,
                "idempotency_key", idempotencyKey);
        return request("POST", "/v1/events", body, idempotencyKey);
    }

    public String listEvents(String agentId, String eventType, Integer limit,
                             Integer offset) throws IOException, InterruptedException {
        return request("GET", "/v1/events" + query(
                "agent_id", agentId, "event_type", eventType,
                "limit", limit, "offset", offset), null, null);
    }

    public String getEvent(String eventId) throws IOException, InterruptedException {
        return request("GET", "/v1/events/" + encodeSegment(eventId), null, null);
    }

    public String submitFeedback(String agentId, String taskId, String kind,
                                 String category, String message, Double score)
            throws IOException, InterruptedException {
        return request("POST", "/v1/feedback", jsonObject(
                "agent_id", agentId, "task_id", taskId, "kind", kind,
                "category", category, "message", message, "score", score), null);
    }

    public String listFeedback(String agentId, Integer limit, Integer offset)
            throws IOException, InterruptedException {
        return request("GET", "/v1/feedback" + query(
                "agent_id", agentId, "limit", limit, "offset", offset), null, null);
    }

    public String submitEvaluation(String agentId, String taskId,
                                   String evaluatorType, List<Criterion> criteria,
                                   String notes)
            throws IOException, InterruptedException {
        StringBuilder criteriaJson = new StringBuilder("[");
        if (criteria != null) {
            for (int i = 0; i < criteria.size(); i++) {
                if (i > 0) {
                    criteriaJson.append(',');
                }
                criteriaJson.append(criteria.get(i).toJson());
            }
        }
        criteriaJson.append(']');
        // RawJson marker: criteria array is already serialized.
        return request("POST", "/v1/evaluations", jsonObject(
                "agent_id", agentId, "task_id", taskId,
                "evaluator_type", evaluatorType,
                "criteria", new RawJson(criteriaJson.toString()),
                "notes", notes), null);
    }

    public String listEvaluations(String agentId, Integer limit, Integer offset)
            throws IOException, InterruptedException {
        return request("GET", "/v1/evaluations" + query(
                "agent_id", agentId, "limit", limit, "offset", offset), null, null);
    }

    public String listRewards(Integer limit, Integer offset)
            throws IOException, InterruptedException {
        return request("GET", "/v1/rewards" + query("limit", limit, "offset", offset),
                null, null);
    }

    /** Recognition is a labeled signal only: no privileges, no certification. */
    public String issueRecognition(String agentId, String rewardId, String level,
                                   String message, String reason, String taskId)
            throws IOException, InterruptedException {
        return request("POST", "/v1/recognition", jsonObject(
                "agent_id", agentId, "reward_id", rewardId, "level", level,
                "message", message, "reason", reason, "task_id", taskId), null);
    }

    public String listRecognition(String agentId, Integer limit, Integer offset)
            throws IOException, InterruptedException {
        return request("GET", "/v1/recognition" + query(
                "agent_id", agentId, "limit", limit, "offset", offset), null, null);
    }

    public String analytics(String agentId) throws IOException, InterruptedException {
        return request("GET", "/v1/analytics/performance"
                + query("agent_id", agentId), null, null);
    }

    // ------------------------------------------------------------------
    // Transport
    // ------------------------------------------------------------------

    private String request(String method, String path, String jsonBody,
                           String idempotencyKey)
            throws IOException, InterruptedException {
        IOException lastError = null;
        for (int attempt = 0; attempt <= maxRetries; attempt++) {
            HttpRequest.Builder builder = HttpRequest.newBuilder()
                    .uri(URI.create(baseUrl + path))
                    .timeout(timeout)
                    .header("Accept", "application/json");
            if (!apiKey.isEmpty()) {
                builder.header("Authorization", "Bearer " + apiKey);
            }
            if (organizationId != null && !organizationId.isEmpty()) {
                builder.header("X-Organization-Id", organizationId);
            }
            if (idempotencyKey != null && !idempotencyKey.isEmpty()) {
                builder.header("Idempotency-Key", idempotencyKey);
            }
            if (jsonBody != null) {
                builder.header("Content-Type", "application/json");
                builder.method(method,
                        HttpRequest.BodyPublishers.ofString(jsonBody, StandardCharsets.UTF_8));
            } else {
                builder.method(method, HttpRequest.BodyPublishers.noBody());
            }

            HttpResponse<String> response;
            try {
                response = http.send(builder.build(),
                        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            } catch (IOException e) {
                lastError = new TreatYourAIException(
                        "Network error contacting TreatYourAI API: " + e.getMessage(), e);
                if (attempt < maxRetries) {
                    sleepBeforeRetry(attempt, null);
                    continue;
                }
                throw lastError;
            }

            int status = response.statusCode();
            if (status >= 200 && status < 300) {
                return response.body();
            }
            TreatYourAIException error = new TreatYourAIException(
                    "TreatYourAI API error (HTTP " + status + ")", status, response.body());
            if ((status == 429 || status >= 500) && attempt < maxRetries) {
                lastError = error;
                sleepBeforeRetry(attempt,
                        response.headers().firstValue("Retry-After").orElse(null));
                continue;
            }
            throw error;
        }
        throw lastError != null ? lastError
                : new TreatYourAIException("Request failed", 0, null);
    }

    private static void sleepBeforeRetry(int attempt, String retryAfter)
            throws InterruptedException {
        long delayMs = 500L << attempt; // 500ms, 1000ms, 2000ms, ...
        if (retryAfter != null) {
            try {
                double seconds = Double.parseDouble(retryAfter.trim());
                delayMs = (long) (Math.min(Math.max(seconds, 0.0), 30.0) * 1000.0);
            } catch (NumberFormatException ignored) {
                // HTTP-date form unsupported; keep exponential backoff.
            }
        }
        if (delayMs > 0) {
            Thread.sleep(delayMs);
        }
    }

    // ------------------------------------------------------------------
    // Minimal JSON writing (requests only)
    // ------------------------------------------------------------------

    /** Pre-serialized JSON fragment, inserted verbatim. */
    private static final class RawJson {
        final String json;

        RawJson(String json) {
            this.json = json;
        }
    }

    /** Build a JSON object from alternating key/value pairs; nulls omitted. */
    static String jsonObject(Object... keysAndValues) {
        StringBuilder sb = new StringBuilder("{");
        boolean first = true;
        for (int i = 0; i + 1 < keysAndValues.length; i += 2) {
            Object value = keysAndValues[i + 1];
            if (value == null) {
                continue;
            }
            if (!first) {
                sb.append(',');
            }
            first = false;
            sb.append(quote(String.valueOf(keysAndValues[i])));
            sb.append(':').append(valueToJson(value));
        }
        return sb.append('}').toString();
    }

    static String jsonObjectFromMap(Map<String, Object> map) {
        if (map == null || map.isEmpty()) {
            return "{}";
        }
        StringBuilder sb = new StringBuilder("{");
        boolean first = true;
        for (Map.Entry<String, Object> entry : map.entrySet()) {
            if (entry.getValue() == null) {
                continue;
            }
            if (!first) {
                sb.append(',');
            }
            first = false;
            sb.append(quote(entry.getKey()));
            sb.append(':').append(valueToJson(entry.getValue()));
        }
        return sb.append('}').toString();
    }

    @SuppressWarnings("unchecked")
    static String valueToJson(Object value) {
        if (value == null) {
            return "null";
        }
        if (value instanceof RawJson) {
            return ((RawJson) value).json;
        }
        if (value instanceof String) {
            return quote((String) value);
        }
        if (value instanceof Boolean) {
            return value.toString();
        }
        if (value instanceof Number) {
            return number(((Number) value).doubleValue());
        }
        if (value instanceof Map) {
            return jsonObjectFromMap((Map<String, Object>) value);
        }
        if (value instanceof List) {
            StringBuilder sb = new StringBuilder("[");
            List<Object> list = (List<Object>) value;
            for (int i = 0; i < list.size(); i++) {
                if (i > 0) {
                    sb.append(',');
                }
                sb.append(valueToJson(list.get(i)));
            }
            return sb.append(']').toString();
        }
        return quote(String.valueOf(value));
    }

    static String quote(String s) {
        StringBuilder sb = new StringBuilder(s.length() + 2);
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"':
                    sb.append("\\\"");
                    break;
                case '\\':
                    sb.append("\\\\");
                    break;
                case '\n':
                    sb.append("\\n");
                    break;
                case '\r':
                    sb.append("\\r");
                    break;
                case '\t':
                    sb.append("\\t");
                    break;
                case '\b':
                    sb.append("\\b");
                    break;
                case '\f':
                    sb.append("\\f");
                    break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
                    break;
            }
        }
        return sb.append('"').toString();
    }

    private static String number(double d) {
        if (d == Math.rint(d) && !Double.isInfinite(d)) {
            return Long.toString((long) d);
        }
        return Double.toString(d);
    }

    private static String query(Object... keysAndValues) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i + 1 < keysAndValues.length; i += 2) {
            Object value = keysAndValues[i + 1];
            if (value == null) {
                continue;
            }
            sb.append(sb.length() == 0 ? '?' : '&');
            sb.append(URLEncoder.encode(String.valueOf(keysAndValues[i]),
                    StandardCharsets.UTF_8));
            sb.append('=');
            sb.append(URLEncoder.encode(String.valueOf(value), StandardCharsets.UTF_8));
        }
        return sb.toString();
    }

    private static String encodeSegment(String segment) {
        return URLEncoder.encode(segment, StandardCharsets.UTF_8)
                .replace("+", "%20");
    }
}

// Copyright © 2026 Devin B. Royal. All Rights Reserved.
