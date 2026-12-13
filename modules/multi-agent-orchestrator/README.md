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

Filesystem MCP also starts with that root as its working directory, so `.` and `invoices/latest.txt` resolve inside `sandbox`, rather than the project directory. The allowed directory remains restricted to that root. An empty local directory is not evidence that Gmail has no messages. Keep `CHAT_NUM_PREDICT=1536` or higher for planning and tool results; a legacy `.env` value of 512 can truncate worker responses.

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

Text attachments use one small deterministic encoding tool after the filesystem worker reads the file. This POC supports **UTF-8 text attachments**, not arbitrary binary uploads.

For email-to-file tasks, the coordinator delegates listing/searching and reading to Gmail separately, using FastAgent's `response_mode="passthrough"` to return each raw MCP result without a model-generated summary. It then delegates saving to the filesystem worker. Native `history_source="orchestrator"` shares those returned results with the next worker; `history_merge_target="child"` keeps worker-internal tool calls in each worker's history, so the coordinator sees only its own delegation tools. The filesystem worker calls the MCP's own `create_directory`, `write_file`, and `read_text_file` tools; there is no application email exporter, content cache, or custom file writer. Models construct the write payload, so this POC does not guarantee byte-for-byte copying of arbitrary messages.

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
- The local Qwen model uses non-thinking mode (`reasoning_effort="none"`), temperature 0.7, and top-p 0.8 for tool calls.
- `MCP_STARTUP_TIMEOUT` bounds FastAgent startup; `MCP_REQUEST_TIMEOUT` bounds MCP requests. `MCP_SERVER_COMMAND` optionally overrides only the Gmail command; leaving it empty uses the pinned YAML configuration. The old custom `MCP_TRACE` flag is no longer used.
- Requests use the history supplied by the browser. Agent history is enabled within each turn so FastAgent can share specialist tool results, then cleared through `load_message_history([])` before and after the request, including failures. One async lock serializes chat requests; health checks remain responsive. FastAgent closes its MCP processes on application shutdown.

Gmail permissions run through FastAgent's native `before_tool_call` hook, which the framework copies to delegated worker instances. Account/mailbox checks and terminal approval happen before model-requested Gmail tools execute.

## Verify

```bash
../../.venv/bin/python -m pytest tests -q
../../.venv/bin/python -m ruff check .
../../.venv/bin/python -m ruff format --check .
```

The default test run uses explicitly labeled test doubles at external boundaries; the two real integration tests are skipped unless enabled. Neither integration test creates drafts or sends email.

Run the two real tests with Ollama running (the HTTP server does not need to be running):

```bash
RUN_LIVE_MCP=1 ../../.venv/bin/python -m pytest tests/test_live_agents.py -v -s
```

1. Retrieve the newest Gmail message **without an invoice filter**, delegate its message ID, subject, and complete body to the filesystem worker, and verify `sandbox/invoices/latest.txt` against an independent Gmail MCP read. This deliberately overwrites that example file.
2. Start from cleared agent histories, ask **the filesystem agent itself** to read that file, and verify that the MCP read result equals the file's complete contents without accessing Gmail.

These tests use real services and the configured Gmail account. They allow 8192 output tokens per model call so a longer message can fit in the MCP write request; model-based transfer may normalize formatting, as described above. Actual message content is not hardcoded in the tests.

A body-comparison failure means the agent changed or truncated Gmail content, even if its final reply reports success. The test allows whitespace, HTML-entity, and typographic-apostrophe normalization, but checks all remaining body characters, including links. A passing filesystem-read test verifies the saved file, not its fidelity to Gmail; check both results.

For a manual HTTP check, keep Ollama and the server running:

```bash
curl --fail --silent http://127.0.0.1:8787/api/health
curl --fail --silent http://127.0.0.1:8787/api/chat \
  --header 'Content-Type: application/json' \
  --data '{"history":[{"role":"user","content":"Create verification.txt containing FASTAGENT_MCP_OK, then read it back. Do not use Gmail."}]}'
```

[Workflow](workflow.md) · [Architecture](architecture.md) · [FastAgent](https://github.com/evalstate/fast-agent) · [Filesystem MCP](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem)
