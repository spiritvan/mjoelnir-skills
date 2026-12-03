---
name: mcp-forge
description: "Scaffold, configure, test, and extend local MCP servers (Python FastMCP or TypeScript) to connect AI agents to Jira, Confluence, Git, Teams/Outlook, or internal lab/fault APIs."
disable-model-invocation: true
---

# MCP Forge

Quickly build, configure, and verify **local Model Context Protocol (MCP) servers** so AI agents can securely connect to your company's internal tools (Jira, Confluence, GitHub/GitLab/Gerrit, Teams/Outlook, or custom HIL/fault-report APIs) and stay easy to extend later.

## Security & Configuration Rules

1. **Env Vars Only for Secrets**: Never hardcode API tokens, PATs, or passwords in code or MCP client config files. Read credentials from environment variables (e.g., `JIRA_BASE_URL`, `JIRA_API_TOKEN`, `LAB_API_KEY`) and provide a `.env.example`.
2. **Read-Only First**: Default new integrations to read-only tools (`get_*`, `list_*`, `search_*`). Only add write/mutating tools (`create_*`, `update_*`) when explicitly requested, and mark them clearly.
3. **Transport**: Use **`stdio`** transport for local single-user CLI/IDE MCPs (simplest, zero open ports). Use Streamable HTTP only if the user explicitly wants a shared local/team service.

## Scaffolding Workflow

1. **Clarify Target & Runtime**:
   - Identify the target system (Jira/Confluence, Git, Teams/Outlook, or custom REST/CLI tool) and preferred runtime: **Python (`mcp` / FastMCP)** or **TypeScript (`@modelcontextprotocol/sdk`)**.
   - Check `~/.mjoelnir/tooling.yaml` if present for base URLs and project keys.
2. **Design Extensible Structure**:
   Scaffold a clean, modular layout so adding a new tool or endpoint takes one file:
   ```text
   <server-name>-mcp/
   ├── README.md           # Setup, env vars, and client config snippets
   ├── .env.example        # Required env vars (never .env committed)
   ├── .gitignore
   ├── src/
   │   ├── server.(py|ts)  # MCP server entry point & tool registration
   │   ├── client.(py|ts)  # Auth + HTTP/CLI wrapper with clear error messages
   │   └── tools/          # One module per domain (issues.py, lab.py, etc.)
   └── tests/              # Smoke/unit tests with mocked responses
   ```
3. **Implement & Verify**:
   - Include strict input schemas (Pydantic in Python, Zod in TypeScript), timeouts on all HTTP/CLI calls, and actionable error messages (never silent failures).
   - Run a local smoke test (import/compile check + unit tests or `mcp` inspector check) before finishing.
4. **Generate Multi-CLI Registration Snippets**:
   Print ready-to-paste config snippets for the user's installed CLIs (Claude Code `.mcp.json`, Codex `~/.codex/config.toml`, Cursor `.cursor/mcp.json`, Antigravity/Gemini CLI `mcpServers` JSON), referencing env vars rather than inline secrets.
5. **Update Vault**: If `~/.mjoelnir/tooling.yaml` exists, offer to record the new local MCP server path and capabilities.
