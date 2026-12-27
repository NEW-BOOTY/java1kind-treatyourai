<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# MCP Documentation

TreatYourAI ships an MCP (Model Context Protocol) **stdio** server under `mcp/`, letting MCP-capable clients record and query recognition/feedback/evaluation data through the same `/v1` API. TECHNICAL_BETA, local only.

## Tools (7)

| Tool | Purpose | Writes? |
|---|---|---|
| `treatyourai_list_agents` | List agents in the configured organization | No |
| `treatyourai_get_agent_history` | Timeline for one agent | No |
| `treatyourai_record_feedback` | Record labeled feedback (source explicit) | Yes |
| `treatyourai_record_evaluation` | Record weighted-criteria evaluation | Yes |
| `issue_recognition` | Issue a recognition record (signal only) | Yes |
| `treatyourai_list_rewards` | List built-in + custom rewards | No |
| `treatyourai_get_analytics` | Performance aggregates (real data only) | No |

Exact tool names/schemas are authoritative in the server's tool listing; if this table and the server disagree, the server wins and this file should be corrected. No tool grants privileges, changes authorization, certifies correctness, or modifies model weights — recognition issued via MCP has exactly the same (non-)effect as via API/dashboard.

## Configuration (environment)

```bash
TREATYOURAI_BASE_URL=http://127.0.0.1:8765
TREATYOURAI_API_KEY=tya_...          # organization-scoped key, shown once at creation
TREATYOURAI_ORGANIZATION_ID=<org_id>
```

The server reads these at startup, speaks MCP over stdio, and calls the backend over HTTP. It holds no state of its own.

## Client configuration example

Generic MCP client entry (adapt paths to your checkout):

```json
{
  "mcpServers": {
    "treatyourai": {
      "command": "python3",
      "args": ["/path/to/platform/mcp/server.py"],
      "env": {
        "TREATYOURAI_BASE_URL": "http://127.0.0.1:8765",
        "TREATYOURAI_API_KEY": "tya_...",
        "TREATYOURAI_ORGANIZATION_ID": "<org_id>"
      }
    }
  }
}
```

Use the actual entry-point filename in `mcp/` if it differs. Prefer injecting the API key from your secret store rather than committing it to a config file.

## Security scoping

- One API key = one organization; the MCP server can only act within that tenant, with that key's role. Use a least-privilege role for read-mostly integrations; only grant write-capable keys to clients that must record events.
- The stdio transport means the client process spawns the server locally; there is no network listener in the MCP server itself. Backend exposure rules still apply (localhost or TLS reverse proxy).
- Automated feedback/evaluations recorded via MCP must be labeled `automated` in provenance — never presented as human judgment.
- Rotate/revoke the key (`/v1/api-keys`) to cut off an MCP client immediately; audit entries attribute actions to the key.
- Prompt-injection caution: agent-generated text recorded as feedback/reason is data, not instruction. Downstream consumers must not execute instructions embedded in recognition/feedback content.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
