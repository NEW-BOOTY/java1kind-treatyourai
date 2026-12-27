<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# TreatYourAI MCP Server

Stdio JSON-RPC 2.0 MCP-style server for TreatYourAI by Devin B. Royal /
JAVA1KIND — AI recognition, feedback, and evaluation infrastructure.
Python 3 standard library only; no dependencies.

**Honest framing:** recognition, feedback, and evaluation are separate
concepts. A reward or recognition record is a labeled signal only: it
never grants privileges, never certifies correctness, and never changes
model weights.

**Status:** TECHNICAL_BETA — not production-qualified.

The server is API-key scoped and exposes exactly 7 tools — no admin
operations:

| Tool | Purpose |
| --- | --- |
| `register_agent` | Register an agent (`name` required) |
| `submit_agent_event` | Submit a lifecycle event (`event_type` required) |
| `submit_feedback` | Record labeled feedback (`agent_id` required) |
| `issue_recognition` | Issue a recognition record (`agent_id` required) |
| `submit_evaluation` | Criteria-based evaluation (`agent_id`, `criteria` required) |
| `retrieve_agent_history` | Agent history (`agent_id` required) |
| `retrieve_agent_analytics` | Performance analytics (optional `agent_id`) |

Supported methods: `initialize`, `ping`, `tools/list`, `tools/call`
(newline-delimited JSON-RPC 2.0 on stdin/stdout).

## Configuration

Environment variables:

- `TREATYOURAI_BASE_URL` — API base URL (default `http://127.0.0.1:8765`)
- `TREATYOURAI_API_KEY` — Bearer API key or session token
- `TREATYOURAI_ORG_ID` — optional organization scope
  (`X-Organization-Id` header)
- `TREATYOURAI_TIMEOUT` — optional per-request timeout in seconds
  (default `10`)

Example MCP client configuration:

```json
{
  "mcpServers": {
    "treatyourai": {
      "command": "python3",
      "args": ["/absolute/path/to/platform/mcp/server.py"],
      "env": {
        "TREATYOURAI_BASE_URL": "http://127.0.0.1:8765",
        "TREATYOURAI_API_KEY": "YOUR_API_KEY",
        "TREATYOURAI_ORG_ID": "YOUR_ORG_ID"
      }
    }
  }
}
```

Keep the API key in your client's secret/env configuration — do not
commit it to source control.

## Run manually

```bash
TREATYOURAI_API_KEY=YOUR_API_KEY python3 server.py
```

Then send newline-delimited JSON-RPC, e.g.:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"demo","version":"0"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

## Tests (offline, stub API)

```bash
python3 test_mcp.py -v
```

<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->
