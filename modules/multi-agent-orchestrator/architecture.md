# Architecture

```mermaid
flowchart TD
    Browser[Browser chat] -->|HTTP| API[FastAPI + Uvicorn]
    API -->|async send| Coordinator[FastAgent coordinator]
    Coordinator -->|agent tool| Files[FastAgent filesystem worker]
    Coordinator -->|agent tool| Mail[FastAgent Gmail worker]
    Files -->|MCP stdio| FS[Filesystem MCP: allowed directory]
    Mail -->|permission hook + MCP stdio| Gmail[Google Workspace MCP]
    Gmail -->|OAuth / HTTPS| Google[Gmail API]
    Coordinator -.->|OpenAI-compatible HTTP| Ollama[Local Ollama]
    Files -.-> Ollama
    Mail -.-> Ollama
```

FastAgent declares the specialists as tools of the coordinator using `@fast.agent(agents=[...])`. It manages the model/tool loop and both MCP clients. The coordinator has no direct filesystem or Gmail tools; workers receive only their own allowlists.

Each agent has its own file: `orchestrator_agent.py`, `filesystem_agent.py`, and `gmail_agent.py`. `agent_setup.py` configures one shared FastAgent instance and registers these agents; it contains no agent prompts or decorators.

Filesystem MCP owns file operations and checks paths against its configured directory. The small `text_attachment` function converts already-read UTF-8 text into Gmail's attachment shape; it does not read files or implement a second filesystem client.

The Gmail permission hook enforces the selected account, `delegateFor="me"`, the tool allowlist, and terminal approval for every model-requested write. It uses FastAgent's native tool-loop hook, which is inherited by delegated worker clones.

Gmail delegations select native `response_mode="passthrough"`, returning each raw MCP result without an intermediate model summary. The coordinator uses `history_source="orchestrator"` to share those results with later delegates and `history_merge_target="child"` to keep worker-internal tool calls in their own histories. After Gmail reads a message, the filesystem worker sees its returned content and calls Filesystem MCP's standard directory/write/read tools itself. There is no custom email export class or cross-server copying implementation. The model constructs the write payload, so exact byte preservation is not guaranteed.

FastAPI validates request histories and awaits FastAgent asynchronously. Chat requests share one framework session and are serialized; history is enabled within the turn and reset through the public `load_message_history([])` API before and after each request. The browser supplies the conversation on each request. The FastAPI lifespan owns the FastAgent context and its MCP cleanup.
