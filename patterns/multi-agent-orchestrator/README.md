# Multi-Agent Orchestrator: FastAPI + FastAgent + MCP

**FastAPI** serves the chat, **FastAgent** coordinates the specialists, and local **MCP servers** handle files and Gmail. All agents share a model. Choose Ollama (default) or OpenAI via FastAgent's native Codex OAuth provider.

![Architecture flow](docs/architecture-flow.svg)

## Setup

Complete the [shared setup](../../README.md#running-a-module) once. Run these commands from this module's directory. FastAgent starts the MCP servers via `npx`.

```bash
ollama pull qwen3.5:latest
```

## Configure and run

Edit [fast-agent.yaml](fast-agent.yaml), then start the server with Ollama. For Codex, use the [command below](#openai-via-codex).

```bash
../../.venv/bin/python src/multi_agent_server.py
```

Open [the chat](http://127.0.0.1:8787) or [the API docs](http://127.0.0.1:8787/docs). FastAgent loads the file directly. The old server flags and application `.env` settings are no longer used.

| YAML setting | Purpose |
| --- | --- |
| `default_model` | Choose `generic.qwen3.5:latest` for local Ollama or `codexresponses.gpt-6-luna` for OpenAI. Keep the model name free of query parameters. |
| `codexresponses.transport` | All Codex agents use SSE. |
| `orchestrator.gmail_codex_options` | `ptc=false` exposes each Gmail tool directly to the mailbox check. Only the Gmail agent uses this option. |
| `generic.base_url` | Local Ollama endpoint. The value `ollama` in `api_key` is a placeholder. |
| `mcp.servers` | MCP commands, arguments and read timeouts in seconds. |
| `mcp.servers.filesystem.cwd` | Allowed directory. The server creates it at startup. Keep the final filesystem argument as `.` to restrict access to that directory. |
| `server` | Uvicorn host and port. |
| `orchestrator` | Gmail account label, timeouts in seconds and generation settings. Set `ui_timeout` to `0` to disable the browser timeout. |

`server` and `orchestrator` are sections specific to this POC. Python reads them from `fast.config`. Keep OAuth tokens and real API keys outside the YAML and the repository.

### Gmail

The coordinator always has two workers, Filesystem and Gmail. Set `orchestrator.gmail_account` to your local MCP account label before starting the server. The example uses `work-renewed`. To authorize Gmail or list your labels, use the MCP server's CLI.

```bash
npx -y google-workspace-mcp@2.4.0 setup
npx -y google-workspace-mcp@2.4.0 accounts list
```

Gmail runs with `--read-only` and exposes only list, search and read operations. For sending with explicit approval, see [Human in the loop](../human-in-the-loop/normal/README.md).

### OpenAI via Codex

Switch the active `default_model` line in the YAML. OpenAI receives prompts and retrieved tool results, including email or file contents. [FastAgent](https://fast-agent.ai/models/providers/openai/) can reuse your Codex session. If you need to sign in, run the following command once.

```bash
uv run --isolated --python ../../.venv/bin/python --with-requirements requirements.txt fast-agent auth provider login codex --method browser
```

Start the server with FastAgent 0.10.83 for Codex streaming. Its MCP version conflicts with the shared LangChain adapter, so `uv` loads these packages in a temporary environment.

```bash
uv run --isolated --python ../../.venv/bin/python --with-requirements requirements.txt python src/multi_agent_server.py
```

## How the orchestrator chooses a worker

The [orchestrator](src/orchestrator_agent.py) declares `agents=["filesystem", "gmail"]`. FastAgent exposes each worker as a tool with a name, a description and a message argument.

- **`description`** tells the calling model when to choose that agent. For “save the latest invoice email”, the orchestrator selects `agent__gmail` to find and read the email, then `agent__filesystem` to save it.
- **`instruction`** tells the agent's own model how to do its job. For example, the filesystem worker must stay inside the sandbox and read back the file to verify the write.

FastAgent 0.10.83 uses the full worker instruction as the tool description if `description` is missing. Each registration copies the function's short docstring into `config.description` because `@fast.agent` in this version has no `description` parameter. The orchestrator is the entry point here. Its own description would be visible to a parent that used it as a tool.

## One shared conversation

This local demo uses one FastAgent session. All tabs and clients connected to the same process share its conversation, including tool results. Refreshing the page clears the visible transcript while FastAgent keeps the context. Choose **Clear Chat** or restart the server to start fresh. Keep the server on localhost.

## Try it

```text
Create notes/hello.txt containing "hello world", then read it back. Do not use Gmail.
```

```text
Search for the latest invoice email and save its actual subject and body to invoices/latest.txt. Do not create drafts or send mail.
```

The coordinator asks Gmail to find a message, then to read it. The Gmail agent sets `tool_result_mode="passthrough"` once so FastAgent returns each MCP result directly. The filesystem worker uses the shared history to write and verify the file. The model constructs the write request, so formatting can change.

## Ownership

Application code lives in `src/` and tests live in `tests/`. Run commands from the module root, where `fast-agent.yaml` and `chat_ui.html` live.

| Component | Responsibility |
| --- | --- |
| [src/multi_agent_server.py](src/multi_agent_server.py) | FastAPI routes, request validation and HTTP lifespan |
| [src/orchestrator_agent.py](src/orchestrator_agent.py) | Coordinator declaration and delegation instructions |
| [src/filesystem_agent.py](src/filesystem_agent.py) | Filesystem worker and its allowed MCP tools |
| [src/gmail_agent.py](src/gmail_agent.py) | Gmail worker declaration and mailbox instructions |
| [src/agent_setup.py](src/agent_setup.py) | Shared configuration, agent registration, and FastAgent session lifecycle |
| `fast-agent.yaml` | Model, MCP servers, HTTP and orchestration settings |
| Filesystem MCP | Directory operations and allowed-path checks |
| Google Workspace MCP | Google OAuth and Gmail APIs |

## HTTP behavior and configuration

- `GET /` serves the chat with the selected model and Gmail configuration.
- `POST /api/chat` accepts `{"message": "Hello"}` and returns `{"reply": "..."}`. FastAgent remembers earlier turns through `use_history=True`.
- `DELETE /api/chat` clears the conversation for all three agents and returns **204**. Files and mail are unaffected.
- Invalid input returns **422**; runtime failures return **500** with `{"error": "..."}`; empty model replies return **502**; an expired chat deadline returns **504**.

The Gmail worker checks the configured account and `delegateFor="me"` before each tool call. Google Workspace MCP enforces read-only access.

## Verify

```bash
../../.venv/bin/python -m pytest tests -q
../../.venv/bin/python -m ruff check src tests
../../.venv/bin/python -m ruff format --check src tests
```

The default test run uses explicitly labeled test doubles at external boundaries; the two real integration tests are skipped unless enabled. Neither integration test creates drafts or sends email.

The live Gmail tests explicitly use Ollama even when the server is configured for OpenAI. Start Ollama and run:

```bash
RUN_LIVE_MCP=1 ../../.venv/bin/python -m pytest tests/test_live_agents.py -v -s
```

1. Retrieve the newest Gmail message **without an invoice filter**, delegate its message ID, subject, and complete body to the filesystem worker, and verify `sandbox/invoices/latest.txt` against an independent Gmail MCP read. This deliberately overwrites that example file.
2. Start from cleared agent histories, ask **the filesystem agent itself** to read that file, and verify that the MCP read result equals the file's complete contents without accessing Gmail.

These tests use real services and the configured Gmail account. They allow 8192 output tokens per model call so a longer message can fit in the MCP write request; model-based transfer may normalize formatting, as described above. Actual message content is not hardcoded in the tests.

A body-comparison failure means the agent changed or truncated Gmail content, even if its final reply reports success. The test allows whitespace, HTML-entity, and typographic-apostrophe normalization, but checks all remaining body characters, including links. A passing filesystem-read test verifies the saved file, not its fidelity to Gmail; check both results.

For a manual HTTP check, keep the server running with your chosen provider.

```bash
curl --fail --silent http://127.0.0.1:8787/api/chat \
  --header 'Content-Type: application/json' \
  --data '{"message":"Create verification.txt containing FASTAGENT_MCP_OK, then read it back. Do not use Gmail."}'
```

[Workflow](workflow.md) · [Architecture](architecture.md) · [FastAgent](https://github.com/evalstate/fast-agent) · [Filesystem MCP](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem)
