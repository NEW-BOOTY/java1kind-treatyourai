<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# TreatYourAI Java SDK

Single-file client (`TreatYourAIClient.java`, package
`xyz.java1kind.treatyourai`) for TreatYourAI by Devin B. Royal /
JAVA1KIND — AI recognition, feedback, and evaluation infrastructure.
Uses `java.net.http` (Java 11+), no dependencies.

**Honest framing:** recognition, feedback, and evaluation are separate
concepts. A reward or recognition record is a labeled signal only: it
never grants privileges, never certifies correctness, and never changes
model weights.

**Status:** TECHNICAL_BETA — not production-qualified.

> **Compile-unverified:** this file was written in an environment with no
> JDK installed (`javac` absent), so it has **not** been compiled or run.
> It is written conservatively for correctness by inspection; please
> compile it in your environment and report any issue. No compile or
> runtime verification is claimed.

Methods return the raw JSON response body as a `String` — parse it with
your JSON library of choice. Request bodies use a minimal hand-rolled
JSON writer with proper string escaping. Retries (default 2) apply to
HTTP 429/5xx and network errors with exponential backoff, respecting a
numeric `Retry-After` header. Errors throw
`TreatYourAIClient.TreatYourAIException` (an `IOException`) carrying
`.status()` and `.responseBody()` — the API error body shape is
`{error: {code, message}, correlation_id}`. List endpoints return
`{items, total, limit, offset}`.

## Compile

```bash
javac -d out TreatYourAIClient.java
```

## Usage

```java
import xyz.java1kind.treatyourai.TreatYourAIClient;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public class Demo {
    public static void main(String[] args) throws Exception {
        TreatYourAIClient client = new TreatYourAIClient(
            "http://127.0.0.1:8765",   // base URL (default in 1-arg ctor)
            "YOUR_API_KEY",            // Bearer API key or session token
            null,                      // optional organization id
            Duration.ofSeconds(10),
            2);                        // max retries

        System.out.println(client.health());

        String agentJson = client.registerAgent(
            "Support Agent", "Tier-1 support", "model-x", "provider-y",
            Map.of("team", "support"));
        System.out.println(agentJson); // parse "id" with your JSON library
        String agentId = "agt_...";    // from the response above

        client.submitEvent("agent.task.completed", agentId, "tsk_1",
            null, null, null, null, "unique-key-per-event");

        client.submitFeedback(agentId, "tsk_1", "positive", "accuracy",
            "Resolved correctly", 5.0);

        client.submitEvaluation(agentId, "tsk_1", "human",
            List.of(new TreatYourAIClient.Criterion("accuracy", 9, 10, 1.0)),
            "solid");

        System.out.println(client.listRewards(null, null));
        client.issueRecognition(agentId, "rwd_...", "gold",
            "Great work", "Consistently accurate resolutions", "tsk_1");

        System.out.println(client.agentHistory(agentId, null, null));
        System.out.println(client.analytics(agentId));
    }
}
```

Compile and run the demo (with the client compiled to `out/`):

```bash
javac -cp out -d out Demo.java
java -cp out Demo
```

Methods: `health`, `registerAgent`, `listAgents`, `getAgent`,
`updateAgent`, `agentHistory`, `submitEvent`, `listEvents`, `getEvent`,
`submitFeedback`, `listFeedback`, `submitEvaluation`, `listEvaluations`,
`listRewards`, `issueRecognition`, `listRecognition`, `analytics`.
Event types are in `TreatYourAIClient.EVENT_TYPES`.

<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
