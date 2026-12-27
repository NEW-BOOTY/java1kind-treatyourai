<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
# TreatYourAI Feedback Protocol v1

- `event-envelope.schema.json` — versioned JSON Schema (draft 2020-12) for the event envelope.
- `examples/` — example payloads for task completion, feedback approval, recognition issuance, and evaluation.

Full specification: `../PROTOCOL_SPECIFICATION.md`. Compatibility: consumers accept any `1.x` envelope, ignore unknown fields, and reject other major versions. Recognition, feedback, and evaluation are separate; a recognition event never grants privileges, certifies correctness, or changes model weights.

<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
