# GenAIX X Assistant (MCP + Local LLM)

Local X (Twitter) assistant with these capabilities:

- Read your latest posts.
- Get latest likes received on your posts.
- Read your latest direct messages (DMs).
- Publish new posts.

The runtime uses MCP with a community X server plus a local Qwen 3.5 router.

## Architecture flow

![Architecture flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## Selected MCP Server

`rafaljanicki/x-twitter-mcp-server` is used as the MCP base because it had the highest star count among the 3 candidate repositories evaluated during this migration.

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Create local config:

```bash
cp .env.example .env
```

3. Configure X credentials in `.env`:

- `TWITTER_API_KEY`
- `TWITTER_API_SECRET`
- `TWITTER_ACCESS_TOKEN`
- `TWITTER_ACCESS_TOKEN_SECRET`
- `TWITTER_BEARER_TOKEN` (if required by your MCP server)

Optional but recommended:

- `X_USER_ID`
- `X_USERNAME`

4. Install and test the selected MCP server (example):

```bash
pip install x-twitter-mcp
x-twitter-mcp-server --help
```

## Run

```bash
python3 main.py run --
```

Chat examples:

- `show my latest posts`
- `show latest likes received`
- `show my latest direct messages`
- `/post Hello from GenAIX`

## DM Fallback

If MCP does not expose a DM tool, the assistant uses official REST fallback:

- `GET /1.1/direct_messages/events/list.json`

This requires OAuth 1.0a credentials (`TWITTER_API_KEY`, `TWITTER_API_SECRET`, `TWITTER_ACCESS_TOKEN`, `TWITTER_ACCESS_TOKEN_SECRET`).

## Local Model

Default updated to:

- `LOCAL_HF_MODEL_ID=Qwen/Qwen3.5-2B`

You can disable LLM routing and use keyword-only routing:

```bash
python3 main.py run -- --disable-llm-router
```

## Security

- Do not commit `.env`.
- Treat logs/output containing account data as sensitive.
