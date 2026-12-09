# Important Methods (Developer Guide)

## 1) Chat Runtime (`src/x_local_assistant/ask_x.py`)

### `parse_args()`

- Loads `.env`.
- Configures MCP transport, limits (`posts/dms/likes`), local LLM router, and DM REST fallback.

### `_route_intent(message, default_limit, generator, args)`

- Chooses final action to execute.
- Order: keyword router -> JSON LLM router -> keyword fallback.

### `_fetch_recent_posts(...)`

- Resolves authenticated identity.
- Calls timeline/search tools using alias matching.
- Normalizes posts as `post_id`, `text`, `created_at`, `like_count`.

### `_fetch_recent_received_likes(...)`

- Gets recent posts first.
- For each post, tries to retrieve users who liked it.
- If liker tools are unavailable, falls back to `like_count` from post details.

### `_fetch_recent_dms(...)`

- Tries MCP DM tools first.
- Falls back to `_fetch_dms_via_rest()` when enabled.

### `_fetch_dms_via_rest(limit)`

- Calls official v1.1 endpoint:
  - `/1.1/direct_messages/events/list.json`
- Requires OAuth1 credentials (`TWITTER_*`).

### `_create_post(...)`

- Publishes a new post using create-post tool aliases.
- Supports argument variants (`text`, `status`, `tweet_text`, `content`).

### `main()`

- Runs interactive chat loop.
- Initializes MCP, routes user messages, executes intent handlers, and prints results.

## 2) MCP Transport (`src/x_local_assistant/mcp_x.py`)

### `StdioMcpClient`

- MCP stdio JSON-RPC client (LSP/NDJSON).
- Implements `initialize`, `tools/list`, `tools/call`.

### `resolve_tool_name(available_tools, aliases)`

- Fuzzy matching for tool names (case-insensitive + normalized).

### `call_tool_with_candidates(client, tool_name, argument_candidates)`

- Tries multiple argument payload variants until one succeeds.

### `extract_payloads(result)` and `walk_dicts(payload)`

- Extracts structured content from heterogeneous MCP responses for robust parsing.

## 3) Launcher (`main.py`)

### `MODULE_BY_COMMAND`

- Exposes the main command mapping:
  - `run -> src.x_local_assistant.ask_x`

## 4) Key Configuration (`.env`)

- MCP: `MCP_SERVER_COMMAND`, `MCP_*_TIMEOUT`.
- X API: `TWITTER_*`.
- Optional identity hints: `X_USER_ID`, `X_USERNAME`.
- Local model: `LOCAL_HF_MODEL_ID=Qwen/Qwen3.5-2B`.
