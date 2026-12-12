# Workflow

## Startup

1. `main()` calls `parse_args()`, which loads `.env` and existing CLI overrides.
2. `create_app()` creates the FastAPI application. Uvicorn runs it on the configured host and port.
3. During FastAPI's lifespan, `agent_session()` in `agent_setup.py` loads `fast-agent.yaml`, overlays the selected model, endpoint, directory, commands, and timeouts into a temporary YAML file, then calls `declare_agents()`.
4. `declare_agents()` calls the registration functions in `filesystem_agent.py`, `gmail_agent.py` (when an account is configured), and `orchestrator_agent.py`. Each file contains one agent's decorator, instructions, and any local tools. The coordinator declares the workers in `agents=[...]`; FastAgent exposes them as agent tools.
5. `async with fast.run()` lets FastAgent start and discover the MCP servers. The application installs the Gmail permission hook before accepting HTTP requests. FastAgent owns shutdown cleanup.

## Every chat request

1. The browser posts `history` to `/api/chat`. Pydantic rejects invalid input before model execution.
2. The async route converts messages to FastAgent's `PromptMessageExtended` type, acquires the chat lock, and calls `await agents.orchestrator.send(messages)` under the chat deadline.
3. FastAgent invokes Ollama through `/v1/chat/completions`. The coordinator can call the filesystem and Gmail workers as tools; FastAgent performs their execution and returns their results to the coordinator.
4. A worker calls only its configured MCP tools. FastAgent handles discovery, schemas, stdio transport, and results; no application JSON-RPC client is involved.
5. FastAPI returns the coordinator's answer as `{"reply": "..."}`. Every agent has history disabled; the next request uses only the history the browser supplies.

## Email to file

The coordinator asks Gmail for the requested real email content, then supplies that content to the filesystem worker. The filesystem worker writes through Filesystem MCP inside the configured root. Instructions forbid inventing missing bodies or writing placeholders after retrieval fails; this content rule relies on model behavior rather than a separate deterministic validator.

## File to email

The filesystem worker reads the requested text through MCP and can use `text_attachment(filename, content)` to encode UTF-8 text without asking the model to invent base64. The coordinator passes the resulting attachment object to Gmail. Gmail uses its normal draft/send tools, each subject to a separate terminal approval. No email is sent merely because a file was created.

## Boundaries

- Filesystem access: enforced by the Filesystem MCP server's allowed directory.
- Gmail scope and write approval: enforced by the application permission hook before MCP execution.
- Model calls, delegation, MCP protocol, and subprocess lifecycle: implemented by FastAgent.
- HTTP routing, validation, and OpenAPI: implemented by FastAPI.
