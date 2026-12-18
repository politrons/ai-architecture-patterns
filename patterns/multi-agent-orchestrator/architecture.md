# Architecture

```mermaid
flowchart TD
    Browser[Browser chat] -->|HTTP| API[FastAPI + Uvicorn]
    API -->|async send| Coordinator[FastAgent coordinator]
    Coordinator -->|agent tool| Files[FastAgent filesystem worker]
    Coordinator -->|agent tool| Mail[FastAgent Gmail worker]
    Files -->|MCP stdio| FS[Filesystem MCP: allowed directory]
    Mail -->|read-only MCP stdio| Gmail[Google Workspace MCP]
    Gmail -->|OAuth / HTTPS| Google[Gmail API]
    Coordinator -.-> Provider{fast-agent.yaml default_model}
    Files -.-> Provider
    Mail -.-> Provider
    Provider -->|generic| Ollama[Local Ollama]
    Provider -->|codexresponses| Codex[FastAgent Codex OAuth · GPT-6 Luna]
```

FastAgent declares the specialists as tools of the coordinator using `@fast.agent(agents=[...])`. It manages the model/tool loop and both MCP clients. The coordinator has no direct filesystem or Gmail tools; workers receive only their own allowlists.

Each agent has its own file in `src/`. The files are `orchestrator_agent.py`, `filesystem_agent.py`, and `gmail_agent.py`. `src/agent_setup.py` configures one shared FastAgent instance and registers these agents.

Filesystem MCP checks paths against its allowed directory. Google Workspace MCP runs with `--read-only`. The Gmail agent checks the configured account and `delegateFor="me"` before each read. [Human in the loop](../human-in-the-loop/normal/README.md) demonstrates sending separately.

The Gmail agent uses `tool_result_mode="passthrough"` to return MCP results directly. The coordinator shares those results with later workers through `history_source="orchestrator"`. The setting `history_merge_target="child"` keeps each worker's internal calls in its own history. The filesystem worker uses the returned content to write the file through Filesystem MCP. The model constructs the write payload, so formatting can change.

FastAPI passes each new message to `agents.orchestrator.send()` and serializes turns in one shared FastAgent session. FastAgent keeps conversation history in memory across requests. All clients share the same context. **Clear Chat** calls `clear()` on each registered agent. FastAPI closes the session and its MCP connections on shutdown.
