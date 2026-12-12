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

The Gmail permission hook enforces the selected account, `delegateFor="me"`, the tool allowlist, and terminal approval for every write. Other workflow rules, including passing real email content between workers and refusing placeholder content, remain explicit agent instructions.

FastAPI validates request histories and awaits FastAgent asynchronously. Chat requests share one framework session and are serialized; `use_history=False` prevents server-side conversation history from carrying into the next HTTP request. The browser supplies the conversation on each request. The FastAPI lifespan owns the FastAgent context and its MCP cleanup.
