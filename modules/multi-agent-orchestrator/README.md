# Local Multi-Agent Orchestrator (Ollama + Gmail MCP)

Proof of concept for orchestrating 3 local agents:

- `orchestrator` (receives chat prompt and decides execution plan)
- `filesystem_agent` (creates/reads/writes files in local sandbox)
- `gmail_agent` (searches/reads/sends emails via Gmail MCP)

## Architecture flow

![Architecture flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## 1) Requirements

### Ollama and local model

```bash
ollama pull qwen3-coder:30b
ollama serve
```

### Gmail MCP (if you want real email flow)

1. Create local config:

```bash
cp .env.example .env
```

2. Authenticate Google Workspace MCP:

```bash
npx -y google-workspace-mcp setup
npx -y google-workspace-mcp accounts list
```

3. Optionally validate permissions:

```bash
npx -y google-workspace-mcp accounts test-permissions work
```

`multi_agent_server.py` automatically loads `.env` on startup.

## 2) Start the multi-agent POC server

```bash
python3 multi_agent_server.py \
  --workdir ./sandbox \
  --mcp-server-command "npx -y google-workspace-mcp serve" \
  --mcp-account "work"
```

If you do not pass `--mcp-account`, the agent will try to run without explicit account selection (depends on MCP server behavior).

You can also start using only `.env`:

```bash
python3 multi_agent_server.py
```

`CHAT_TIMEOUT` controls timeout per individual Ollama call.
`CHAT_UI_TIMEOUT` controls total browser request timeout (`0` disables browser timeout).
`CHAT_NUM_PREDICT` limits max generated tokens per Ollama call (default `512`) to prevent very long turns.
`MCP_STARTUP_TIMEOUT` and `MCP_REQUEST_TIMEOUT` control Gmail MCP timeouts.
`MCP_TRACE=1` prints MCP connection/request trace logs to stdout for debugging stuck calls.

Recommended while debugging hangs:

```bash
MCP_TRACE=1 MCP_STARTUP_TIMEOUT=20 MCP_REQUEST_TIMEOUT=20 CHAT_UI_TIMEOUT=0 python3 multi_agent_server.py
```

## 3) Open chat

`http://127.0.0.1:8787`

## 4) Example prompts

### Case A: create file and send email with attachment

```text
Create a file named reportes/hello.txt with content "hello world". Then send an email to foo@bar.com with subject "POC attachment" and attach that file.
```

### Case B: search email and copy it to a local file

```text
Find the latest email containing "invoice". Read the most relevant email and save its content to ./sandbox/outputs/invoice.txt
```

## Internal flow

1. `orchestrator` receives the prompt and decides delegations.
2. If disk tasks are needed, it delegates to `filesystem_agent`.
3. If Gmail tasks are needed, it delegates to `gmail_agent`.
4. Gmail agent uses MCP tools with name fallback (`search/read/send/draft`) for compatibility.
5. Orchestrator summarizes executed steps and final outcome for the user.

## Troubleshooting `invalid_grant`

If you see authentication error `invalid_grant`, OAuth token is usually expired/revoked.
Re-authenticate the account:

```bash
npx -y google-workspace-mcp accounts list
npx -y google-workspace-mcp accounts remove work
npx -y google-workspace-mcp accounts add work
npx -y google-workspace-mcp accounts test-permissions work
```

Then restart `multi_agent_server.py`.

Note: this project uses Gmail via MCP OAuth.
Legacy IMAP credentials (`GMAIL_USER`/`GMAIL_PASSWORD`) are not required for this POC.
