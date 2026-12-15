# Workflow

## Startup

1. The entry point in `src/multi_agent_server.py` calls `declare_agents()`. FastAgent reads `fast-agent.yaml` directly and exposes its settings through `fast.config`.
2. `src/agent_setup.py` checks the Gmail account label and registers both workers. The coordinator declares `agents=["filesystem", "gmail"]` in `src/orchestrator_agent.py`.
3. Uvicorn starts FastAPI using the YAML `server` section. During startup, `agent_session(fast)` enters `fast.run()` and attaches the Gmail mailbox check.
4. FastAPI stores the running agents in `app.state.agents` and shares them across requests. FastAgent closes the MCP processes at shutdown.

## Every chat request

1. The browser sends only the latest message to `POST /api/chat` as `{"message": "..."}`.
2. FastAPI validates the message and calls `await agents.orchestrator.send(request.message)`. FastAgent uses its existing conversation history.
3. FastAgent uses the selected provider for all agents. The default `generic` provider calls Ollama. The `codexresponses` provider uses Codex OAuth and SSE. Only Gmail adds `ptc=false` so the mailbox check receives named tool calls.
4. A worker calls only its configured MCP tools. FastAgent handles discovery, schemas, stdio transport, and results; no application JSON-RPC client is involved.
5. FastAPI returns `{"reply": "..."}`. FastAgent retains context for the next turn. All tabs share one conversation.
6. **Clear Chat** calls `DELETE /api/chat`. FastAPI waits for the current turn to finish and calls FastAgent's `clear()` on each agent.

## Email to file

1. The coordinator delegates listing/searching to Gmail, then reading the selected message ID in a second delegation.
2. Gmail calls standard MCP tools such as `listGmailMessages` or `searchGmail`, then `readGmailMessage(format="full")`.
3. The Gmail agent sets `tool_result_mode="passthrough"` at registration. FastAgent returns each MCP result directly to the coordinator. Internal calls stay in the worker's history.
4. The coordinator delegates saving to the filesystem worker. FastAgent initializes that worker with the coordinator's history using `history_source="orchestrator"`, including the complete returned Gmail body.
5. The filesystem worker calls `create_directory`, `write_file`, and `read_text_file` through Filesystem MCP. The MCP server performs file I/O and checks the allowed root.

The application has no email parser, reference cache, or custom file writer. Agents are instructed to report retrieval failures and avoid placeholders; these semantic decisions and the write payload are model-driven, not a byte-for-byte copy guarantee.

## Boundaries

- Filesystem access: enforced by the Filesystem MCP server's allowed directory.
- Gmail MCP runs in read-only mode. The agent checks the mailbox before reading. See [Human in the loop](../human-in-the-loop/normal/README.md) for sending with approval.
- Model calls, delegation, MCP protocol, and subprocess lifecycle: implemented by FastAgent.
- HTTP routing, validation, and OpenAPI: implemented by FastAPI.
