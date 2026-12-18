# X Assistant Playbook

## Goal

This local assistant is specialized in X operations:

- read latest user posts
- get latest likes received on those posts
- read latest direct messages
- publish new posts

## Operational Rules

1. Prefer MCP tools when available.
2. Handle tool name differences with aliases (`snake_case`, `camelCase`).
3. For DMs, if MCP has no DM tool, use REST v1.1 fallback with OAuth1.
4. Never invent IDs, usernames, or metrics.

## Extraction Rules

### Posts

- Required fields: `post_id`, `text`.
- Optional fields: `created_at`, `like_count`.

### Received Likes

- If a `liking users` tool exists, return users per post.
- Otherwise return `like_count` per post when available.

### DMs

- Prioritize `message_create.message_data.text`.
- Sort by descending date.

## Publishing

- Do not publish empty text.
- Return post ID when available.

## Security

- Keep credentials in `.env`.
- Never print full secrets in output.
