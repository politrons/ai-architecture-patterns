# Multi-Agent Orchestrator: FastAPI + FastAgent + MCP

A small local POC: **FastAPI** exposes the chat, **FastAgent** coordinates specialist agents and runs their model/tool loops, and **MCP servers** implement filesystem and Gmail operations. All agents use one local Ollama model through its OpenAI-compatible endpoint.

![Architecture flow](docs/architecture-flow.svg)

## Setup

Use the repository's shared Python environment; its root `requirements.txt` already declares FastAPI, Uvicorn, FastAgent, httpx, Pydantic, python-dotenv, PyYAML, and pytest. Run the following commands **from this module's directory**:

```bash
test -f .env || cp .env.example .env
ollama pull qwen3.5:latest
../../.venv/bin/python multi_agent_server.py
```

Open **http://127.0.0.1:8787** for chat or **http://127.0.0.1:8787/docs** for the HTTP API. Node.js/npm must be available: FastAgent starts the two pinned MCP servers using `npx`; the first start may download them. For the initial download, increase `MCP_STARTUP_TIMEOUT` if necessary.

The default allowed filesystem root is `./sandbox`; it is created at startup. Existing `.env`, sandbox files, and Google credentials are preserved. `fast-agent.yaml` holds the model endpoint and MCP commands; existing CLI/environment settings override their corresponding values in a temporary configuration, without rewriting the YAML or changing process environment variables.

### Enable Gmail

Filesystem tasks work without Google authorization. To enable the Gmail worker, authenticate the community Google Workspace MCP server and select an account label:

```bash
npx -y google-workspace-mcp@2.4.0 setup
npx -y google-workspace-mcp@2.4.0 accounts list
../../.venv/bin/python multi_agent_server.py --mcp-account work-renewed
```

Use a label actually listed by `accounts list`, or set `MCP_GMAIL_ACCOUNT` in `.env`. Every Gmail call requires `delegateFor: "me"`, selecting the authenticated mailbox and avoiding MCP 2.4.0's invalid account-label fallback. For `invalid_grant`, renew authorization under a new label using `accounts add <new-label>` and select it; do not delete accounts shared by other applications.

Gmail defaults to search/read. Draft creation and sending each require typing **APPROVE** in the server terminal after inspecting the arguments. A server without an interactive terminal denies Gmail writes. The browser does not act as an approval mechanism.

## Try it

```text
Create notes/hello.txt containing "hello world", then read it back. Do not use Gmail.
```

```text
Search for the latest invoice email and save its actual subject and body to invoices/latest.txt. Do not create drafts or send mail.
```

```text
Read notes/hello.txt and prepare a draft to recipient@example.com with subject "Local POC" and that file as a text attachment. Do not send it.
```

Text attachments use one small deterministic encoding tool after the filesystem worker reads the file. This POC supports **UTF-8 text attachments**, not arbitrary binary uploads. The instructions require real email bodies before copying mail; this is a model instruction, not a deterministic content-verification system.

## Ownership

| Component | Responsibility |
| --- | --- |
| `multi_agent_server.py` | FastAPI routes, request validation, CLI settings, HTTP lifespan |
| `orchestrator_agent.py` | Coordinator declaration and delegation instructions |
| `filesystem_agent.py` | Filesystem worker declaration and text attachment tool |
| `gmail_agent.py` | Gmail worker declaration and mailbox instructions |
| `agent_setup.py` | Shared configuration, agent registration, and FastAgent session lifecycle |
| `agent_policy.py` | Gmail account/tool scope and explicit write approval |
| `fast-agent.yaml` | Ollama endpoint and pinned MCP subprocesses |
| Filesystem MCP | Directory operations and allowed-path checks |
| Google Workspace MCP | Google OAuth and Gmail APIs |

The former `multi_agent_runtime.py`, `filesystem_sandbox.py`, and `ollama_local.py` are removed. FastAgent owns MCP discovery, transport, model calls, history handling, and tool execution; there are no custom JSON-RPC clients, fallback tool schemas, or handwritten model/tool loops. MCP is the protocol; FastAgent and FastAPI are framework choices, not universal market standards.

## HTTP behavior and configuration

- `GET /` serves the browser chat; `GET /api/health` reports runtime settings and Ollama reachability.
- `POST /api/chat` accepts a nonempty `history` of `{role: "user" | "assistant", content: "..."}` and returns `{"reply": "..."}`.
- Invalid input returns **422**; runtime failures return **500** with `{"error": "..."}`; empty model replies return **502**; an expired chat deadline returns **504**.
- `CHAT_TIMEOUT` bounds the complete chat turn; `CHAT_UI_TIMEOUT=0` disables the browser timeout. `CHAT_NUM_PREDICT` sets the model output-token limit; the default is 1536.
- `MCP_STARTUP_TIMEOUT` bounds FastAgent startup; `MCP_REQUEST_TIMEOUT` bounds MCP requests. `MCP_SERVER_COMMAND` optionally overrides only the Gmail command; leaving it empty uses the pinned YAML configuration. The old custom `MCP_TRACE` flag is no longer used.
- Requests use the history supplied by the browser. All three agents have `use_history=False`; one async lock serializes chat requests sharing the same agent session. Health checks remain responsive while agents await model/tool responses. FastAgent closes its MCP processes on application shutdown.

## Verify

```bash
../../.venv/bin/python -m pytest tests -q
../../.venv/bin/python -m ruff check .
../../.venv/bin/python -m ruff format --check .
```

The tests use explicitly labeled test doubles at external boundaries and never send email. For a live check, keep Ollama and the server running:

```bash
curl --fail --silent http://127.0.0.1:8787/api/health
curl --fail --silent http://127.0.0.1:8787/api/chat \
  --header 'Content-Type: application/json' \
  --data '{"history":[{"role":"user","content":"Create verification.txt containing FASTAGENT_MCP_OK, then read it back. Do not use Gmail."}]}'
```

[Workflow](workflow.md) · [Architecture](architecture.md) · [FastAgent](https://github.com/evalstate/fast-agent) · [Filesystem MCP](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem)
