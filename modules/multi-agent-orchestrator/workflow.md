# Workflow

## Startup

1. `main()` calls `parse_args()`, which loads `.env` and existing CLI overrides.
2. `create_app()` creates the FastAPI application. Uvicorn runs it on the configured host and port.
3. During FastAPI's lifespan, `agent_session()` in `agent_setup.py` loads `fast-agent.yaml`, overlays the selected model, endpoint, directory, commands, and timeouts into a temporary YAML file, then calls `declare_agents()`.
4. `declare_agents()` calls the registration functions in `filesystem_agent.py`, `gmail_agent.py` (when an account is configured), and `orchestrator_agent.py`. Each file contains one agent's decorator, instructions, and any local tools. The coordinator declares the workers in `agents=[...]`; FastAgent exposes them as agent tools.
5. `async with fast.run()` lets FastAgent start and discover the MCP servers. The application installs the Gmail permission hook before accepting HTTP requests. FastAgent owns shutdown cleanup.

## Every chat request

1. The browser posts `history` to `/api/chat`. Pydantic rejects invalid input before model execution.
2. The async route converts messages to FastAgent's `PromptMessageExtended` type, acquires the chat lock, clears previous framework history, and calls `await agents.orchestrator.send(messages)` under the chat deadline. A `finally` block clears history again, including errors/cancellation.
3. FastAgent invokes Ollama through `/v1/chat/completions`. The coordinator can call the filesystem and Gmail workers as tools; FastAgent performs their execution and returns their results to the coordinator.
4. A worker calls only its configured MCP tools. FastAgent handles discovery, schemas, stdio transport, and results; no application JSON-RPC client is involved.
5. FastAPI returns the coordinator's answer as `{"reply": "..."}`. History is shared inside this turn; the next request starts from the history the browser supplies.

## Email to file

1. The coordinator delegates listing/searching to Gmail, then reading the selected message ID in a second delegation.
2. Gmail calls standard MCP tools such as `listGmailMessages` or `searchGmail`, then `readGmailMessage(format="full")`.
3. Each Gmail delegation uses `response_mode="passthrough"` to return the raw tool result without summarizing it. Internal worker calls remain in the worker's history with `history_merge_target="child"`.
4. The coordinator delegates saving to the filesystem worker. FastAgent initializes that worker with the coordinator's history using `history_source="orchestrator"`, including the complete returned Gmail body.
5. The filesystem worker calls `create_directory`, `write_file`, and `read_text_file` through Filesystem MCP. The MCP server performs file I/O and checks the allowed root.

The application has no email parser, reference cache, or custom file writer. Agents are instructed to report retrieval failures and avoid placeholders; these semantic decisions and the write payload are model-driven, not a byte-for-byte copy guarantee. The framework history is cleared at the request boundary.

## File to email

The filesystem worker reads the requested text through MCP and can use `text_attachment(filename, content)` to encode UTF-8 text without asking the model to invent base64. The coordinator passes the resulting attachment object to Gmail. Gmail uses its normal draft/send tools, each subject to a separate terminal approval. No email is sent merely because a file was created.

## Boundaries

- Filesystem access: enforced by the Filesystem MCP server's allowed directory.
- Gmail scope and write approval: enforced by the application permission hook before MCP execution.
- Model calls, delegation, MCP protocol, and subprocess lifecycle: implemented by FastAgent.
- HTTP routing, validation, and OpenAPI: implemented by FastAPI.
