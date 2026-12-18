# Main Workflow

This document describes the runtime flow of the local X assistant.

## 1. Entry Point

1. Launcher command:
   - `python3 main.py run --`
2. `main.py` forwards to:
   - `src.x_local_assistant.ask_x`

## 2. Initialization

1. `ask_x.parse_args()` loads `.env` and CLI params.
2. A stdio MCP client is created (`StdioMcpClient`) using `MCP_SERVER_COMMAND`.
3. Available tools are fetched with `tools/list`.
4. Optional local LLM router is initialized (`Qwen/Qwen3.5-2B`).

## 3. Intent Routing

For each user message:

1. Keyword routing is always applied.
2. JSON LLM routing is applied when enabled.
3. Supported intents:
   - `recent_posts`
   - `recent_received_likes`
   - `recent_dms`
   - `create_post`
   - `help`

## 4. Intent Execution

## `recent_posts`

1. Resolve identity (`X_USER_ID`/`X_USERNAME` or identity tool).
2. Try `search_twitter` (`from:username`) or timeline tools.
3. Normalize posts (`post_id`, `text`, `created_at`, `like_count`).

## `recent_received_likes`

1. Reuse `recent_posts` to get latest posts.
2. For each post:
   - try liking-users tool aliases (`getLikingUsers`, etc.)
   - fallback to post detail tool for `like_count`

## `recent_dms`

1. Try MCP DM tool aliases.
2. If unavailable/failing and fallback is enabled:
   - call official REST endpoint `GET /1.1/direct_messages/events/list.json`.

## `create_post`

1. Detect text to publish (`/post ...`, `publish: ...`, quoted text).
2. Call create-post tool aliases (`createPost`, `post_tweet`, etc.).

## 5. Render

- Human mode: prints summarized posts/likes/dms/publish results.
- JSON mode (`--json-output`): prints full structured payload.
