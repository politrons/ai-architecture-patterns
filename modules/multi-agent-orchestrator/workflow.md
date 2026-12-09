# Technical Orchestration Workflow (3 LLMs)

This document explains, at method-call level, how the flow runs for a prompt like:

`give me the latest email and write it to sandbox/last_email.txt`

## 1) Involved Components

- `multi_agent_server.py`
  - HTTP entry point and dependency wiring.
- `OrchestratorAgent` in `multi_agent_runtime.py`
  - Decides which sub-agent to delegate to via tool-calling.
- `GmailAgent` in `multi_agent_runtime.py`
  - Executes Gmail tasks (search/read/send).
- `FilesystemAgent` in `multi_agent_runtime.py`
  - Executes local filesystem tasks.
- `GmailMcpGateway` + `_StdioMcpClient` in `multi_agent_runtime.py`
  - MCP stdio bridge to call `google-workspace-mcp` tools.
- `OllamaLocalClient` in `ollama_local.py`
  - Shared transport to Ollama `/api/chat` for all 3 agents.
- `FilesystemSandbox` in `filesystem_sandbox.py`
  - Safety boundary for file operations.

## 2) Bootstrap and Wiring

1. `main()` in `multi_agent_server.py` loads `.env` via `_load_env_file(...)`.
2. `main()` creates a single `OllamaLocalClient` instance.
3. `main()` creates `FilesystemSandbox(workdir)`.
4. `main()` creates `FilesystemAgent`, `GmailMcpGateway`, `GmailAgent`, `OrchestratorAgent`.
5. `main()` injects `OrchestratorAgent` into `ChatHandler.orchestrator`.

Result: server is ready to process prompts at `POST /api/chat`.

## 3) End-to-End Flow for "latest email -> last_email.txt"

### 3.1 HTTP Input

1. Frontend sends `POST /api/chat` with `history`.
2. `ChatHandler.do_POST(...)` in `multi_agent_server.py` validates JSON and extracts `history`.
3. `ChatHandler.do_POST(...)` in `multi_agent_server.py` calls `self.orchestrator.run(history)` in `multi_agent_runtime.py`.

### 3.2 Orchestrator Loop (LLM #1)

1. `OrchestratorAgent.run(...)` in `multi_agent_runtime.py` builds `messages` with orchestrator system prompt.
2. It defines orchestrator tools via `orchestrator_tools_schema()` in `multi_agent_runtime.py`:
   - `delegate_gmail`
   - `delegate_filesystem`
3. On each loop iteration:
   - calls `ollama_client.chat_once(messages=..., tools=...)` in `ollama_local.py`
   - inspects `assistant_msg.tool_calls`
4. If `tool_calls` exist, it executes each one:
   - parses arguments via `_parse_tool_arguments(...)` in `multi_agent_runtime.py`
   - routes by `name` to the right sub-agent
   - appends tool result as `role=tool` message in orchestrator context
5. When there are no more `tool_calls`, it returns final text response.

### 3.3 Gmail Delegation (LLM #2)

For this case, orchestrator typically calls `delegate_gmail` first.

1. `delegate_gmail` branch in `OrchestratorAgent.run(...)` (`multi_agent_runtime.py`):
   - builds `augmented_task`
   - calls `gmail_agent.run(augmented_task)` in `multi_agent_runtime.py`
2. `GmailAgent.run(...)` in `multi_agent_runtime.py` creates context and executes `_chat_with_tools(...)`.
3. `GmailAgent._chat_with_tools(...)` in `multi_agent_runtime.py` defines Gmail tools with `gmail_tools_schema()` in `multi_agent_runtime.py`:
   - `gmail_search_emails`
   - `gmail_read_email`
   - `gmail_send_email`
4. First Gmail sub-loop (typical):
   - `ollama_client.chat_once(...)` in `ollama_local.py` returns tool call `gmail_search_emails`
   - `GmailAgent._execute_tool(...)` in `multi_agent_runtime.py` calls `GmailMcpGateway.search_emails(...)` in `multi_agent_runtime.py`
5. Inside `GmailMcpGateway.search_emails(...)` in `multi_agent_runtime.py`:
   - opens `_StdioMcpClient(...)` in `multi_agent_runtime.py` (context manager)
   - `_StdioMcpClient.__enter__()` -> `_start_process(...)` -> `initialize()` in `multi_agent_runtime.py`
   - `initialize()` performs `request("initialize", ...)` and `notify("notifications/initialized", ...)` in `multi_agent_runtime.py`
   - `list_tools()` performs `request("tools/list", {})` in `multi_agent_runtime.py`
   - `_tool_candidates(...)` in `multi_agent_runtime.py` resolves actual search tool name
   - `_call_with_candidates(...)` in `multi_agent_runtime.py` tries argument variants
   - each attempt uses `call_tool(...)` -> `request("tools/call", ...)` in `multi_agent_runtime.py`
   - parses response with `_extract_records_from_tool_result(...)` in `multi_agent_runtime.py`
   - normalizes and returns `results`
6. Second Gmail sub-loop (typical):
   - Gmail LLM picks a `message_id` from `results`
   - emits tool call `gmail_read_email`
   - `GmailAgent._execute_tool(...)` in `multi_agent_runtime.py` calls `GmailMcpGateway.read_email(...)` in `multi_agent_runtime.py`
   - `read_email(...)` in `multi_agent_runtime.py` repeats pattern: `list_tools` -> `_tool_candidates` -> `_call_with_candidates`
   - returns `email` payload with body/subject/from/to/date
7. Gmail loop close in `GmailAgent._chat_with_tools(...)` (`multi_agent_runtime.py`):
   - when no more tools are requested, it builds consolidated JSON
   - includes `search_results` and `selected_email`
8. `OrchestratorAgent.run(...)` in `multi_agent_runtime.py` stores this JSON in `last_gmail_memory`.

### 3.4 Filesystem Delegation (LLM #3)

After `selected_email` is available, orchestrator typically calls `delegate_filesystem`.

1. `delegate_filesystem` branch in `OrchestratorAgent.run(...)` (`multi_agent_runtime.py`):
   - builds `augmented_task`
   - injects Gmail context:
     - serialized `selected_email` JSON
   - calls `filesystem_agent.run(augmented_task)` in `multi_agent_runtime.py`
2. `FilesystemAgent.run(...)` in `multi_agent_runtime.py` calls `_chat_with_tools(...)`.
3. `FilesystemAgent._chat_with_tools(...)` in `multi_agent_runtime.py` defines tools with `filesystem_tools_schema()` in `multi_agent_runtime.py`:
   - `fs_set_workdir`, `fs_get_workdir`, `fs_list_dir`, `fs_read_file`, `fs_write_file`, `fs_append_file`
4. Filesystem sub-loop (typical):
   - `ollama_client.chat_once(...)` in `ollama_local.py` emits `fs_write_file`
   - `_execute_tool("fs_write_file", ...)` in `multi_agent_runtime.py` calls:
     - `FilesystemSandbox.write_file(...)` in `filesystem_sandbox.py`
     - `FilesystemSandbox._resolve_in_root(...)` in `filesystem_sandbox.py` to enforce sandbox path safety
   - returns JSON with:
     - `written_file`
     - `absolute_path`
5. Filesystem loop close in `FilesystemAgent._chat_with_tools(...)` (`multi_agent_runtime.py`):
   - when no more tools are requested, it adds consolidated memory:
     - `written_files`
     - `written_absolute_paths`
     - optional `read_files`
6. `OrchestratorAgent.run(...)` in `multi_agent_runtime.py` stores this JSON in `last_fs_memory`.

### 3.5 Final Chat Response

1. `OrchestratorAgent.run(...)` in `multi_agent_runtime.py` runs one more `chat_once(...)` (implemented in `ollama_local.py`) iteration with full tool context.
2. With no further `tool_calls`, it generates final status text.
3. `ChatHandler.do_POST(...)` in `multi_agent_server.py` returns `{"reply": <final_text>}`.

## 4) How Ollama Orchestrates Across the 3 LLMs

There are 3 logical agents, but one shared `OllamaLocalClient` instance and one Ollama endpoint.
The separation into "LLM #1 / #2 / #3" is achieved via isolated per-agent context:

1. Each agent builds its own `messages` with a dedicated system prompt.
2. Each agent exposes a different tool set:
   - Orchestrator: delegation tools.
   - Gmail: email tools.
   - Filesystem: file tools.
3. Each agent runs its own tool-calling loop:
   - Orchestrator: `max_tool_rounds=10`
   - Gmail: `max_tool_rounds=8`
   - Filesystem: `max_tool_rounds=8`
4. Orchestrator never executes Gmail/filesystem actions directly:
   - orchestrator LLM chooses a delegation tool call
   - runtime executes sub-agent
   - result is fed back as `role=tool`
   - orchestrator LLM decides next step

In short: Ollama performs iterative planning via tool-calling, while runtime code performs actual routing and execution.

## 5) Error Handling and Failure Points

1. Gmail MCP error (example: `invalid_grant`):
   - surfaces in `_StdioMcpClient.request(...)` when JSON-RPC returns `error`
   - `GmailAgent._execute_tool(...)` catches exception and returns `Tool error: ...`
   - orchestrator receives that tool result and may end with a functional error message
2. Sandbox path violation:
   - `FilesystemSandbox._resolve_in_root(...)` raises if path escapes configured root.
3. Malformed tool arguments:
   - `_parse_tool_arguments(...)` attempts JSON parsing and falls back to `{}` on failure.

## 6) Sequence Summary (Diagram)

```mermaid
sequenceDiagram
    participant UI as Chat UI
    participant HTTP as ChatHandler.do_POST
    participant O as OrchestratorAgent (LLM #1)
    participant G as GmailAgent (LLM #2)
    participant GW as GmailMcpGateway
    participant MCP as google-workspace-mcp
    participant F as FilesystemAgent (LLM #3)
    participant FS as FilesystemSandbox

    UI->>HTTP: POST /api/chat (history)
    HTTP->>O: run(history)
    O->>O: chat_once + tools(delegate_*)
    O->>G: delegate_gmail(task)
    G->>G: chat_once + tools(gmail_*)
    G->>GW: search_emails(query)
    GW->>MCP: initialize/tools.list/tools.call(search)
    MCP-->>GW: search results
    GW-->>G: normalized results
    G->>GW: read_email(message_id)
    GW->>MCP: tools.call(read)
    MCP-->>GW: email body
    GW-->>G: selected_email JSON
    G-->>O: tool result (selected_email)
    O->>F: delegate_filesystem(task + selected_email)
    F->>F: chat_once + tools(fs_*)
    F->>FS: write_file(last_email.txt, body)
    FS-->>F: ok + absolute_path
    F-->>O: tool result (written_files)
    O->>O: final chat_once (no tools)
    O-->>HTTP: final text
    HTTP-->>UI: { reply }
```

## 7) Quick Map of Key Methods

- HTTP entry:
  - `multi_agent_server.py::ChatHandler.do_POST(...)` -> `multi_agent_runtime.py::OrchestratorAgent.run(...)`
- Orchestration:
  - `multi_agent_runtime.py::OrchestratorAgent.run(...)`
  - `multi_agent_runtime.py::orchestrator_tools_schema()`
- Gmail delegation:
  - `multi_agent_runtime.py::GmailAgent.run(...)`
  - `multi_agent_runtime.py::GmailAgent._chat_with_tools(...)`
  - `multi_agent_runtime.py::GmailAgent._execute_tool(...)`
  - `multi_agent_runtime.py::GmailMcpGateway.search_emails(...)`
  - `multi_agent_runtime.py::GmailMcpGateway.read_email(...)`
- MCP transport:
  - `multi_agent_runtime.py::_StdioMcpClient.__enter__()`
  - `multi_agent_runtime.py::_StdioMcpClient.initialize()`
  - `multi_agent_runtime.py::_StdioMcpClient.request(...)`
  - `multi_agent_runtime.py::_StdioMcpClient.call_tool(...)`
- Filesystem delegation:
  - `multi_agent_runtime.py::FilesystemAgent.run(...)`
  - `multi_agent_runtime.py::FilesystemAgent._chat_with_tools(...)`
  - `multi_agent_runtime.py::FilesystemAgent._execute_tool(...)`
  - `filesystem_sandbox.py::FilesystemSandbox.write_file(...)`
  - `filesystem_sandbox.py::FilesystemSandbox._resolve_in_root(...)`
