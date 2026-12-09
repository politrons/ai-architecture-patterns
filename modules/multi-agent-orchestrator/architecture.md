# Architecture

## Current POC (3-agent orchestration)

### 1) `multi_agent_server.py`

Web/API layer for the new orchestration mode:

- Runs `ThreadingHTTPServer`
- Serves `chat_ui.html` on `/`
- Endpoints:
  - `GET /api/health`
  - `POST /api/chat`
- Wires all runtime components:
  - `OllamaLocalClient`
  - `FilesystemSandbox`
  - `FilesystemAgent`
  - `GmailMcpGateway`
  - `GmailAgent`
  - `OrchestratorAgent`

### 2) `multi_agent_runtime.py`

Multi-agent runtime and delegation logic:

- `OrchestratorAgent`:
  - Receives user prompt/history
  - Decides delegation via tools:
    - `delegate_filesystem`
    - `delegate_gmail`
  - Chains both agents in the same turn when needed
- `FilesystemAgent`:
  - Uses local filesystem tools (`fs_write_file`, `fs_read_file`, etc.)
  - Executes inside `FilesystemSandbox`
- `GmailAgent`:
  - Uses Gmail tools (`gmail_search_emails`, `gmail_read_email`, `gmail_send_email`)
  - Delegates real transport to `GmailMcpGateway`
- `GmailMcpGateway`:
  - Minimal MCP stdio JSON-RPC client
  - Discovers/uses search/read/send tools with fallback names
  - Supports draft-send fallback and attachment argument variants

### 3) `filesystem_sandbox.py`

Filesystem safety boundary:

- Root-constrained path resolution
- File operations:
  - list
  - read
  - write
  - append

### 4) `ollama_local.py`

Local LLM transport:

- `/api/chat` calls to Ollama
- health checks
- shared client used by all three agents
