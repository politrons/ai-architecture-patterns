# Gmail assistant workflow

1. From this module's directory, `../../../.venv/bin/python -m gmail_assistant` uses the repository's shared interpreter and loads the agent from `src/gmail_assistant/agent.py`. For `--message`, the application defers execution until the permission hook is installed; FastAgent 0.7.22 would otherwise execute that message before yielding from `run()`.
2. `python-dotenv` reads the existing module `.env`; `fast-agent.yaml` configures Ollama and the pinned Google Workspace MCP subprocess.
3. FastAgent connects over **MCP stdio**, discovers the server's tools, and exposes only this agent's Gmail allowlist.
4. The user request and available tool schemas go to Ollama's **OpenAI-compatible HTTP endpoint**. The model chooses a tool or answers from conversation context.
5. Before each MCP call, FastAgent invokes our permission hook: reject unknown tools/accounts or a missing/different `delegateFor`, allow scoped reads with `delegateFor: "me"`, and require terminal `APPROVE` for writes. Noninteractive writes are rejected.
6. Google Workspace MCP loads credentials using the `account` label, passes `delegateFor: "me"` as Gmail's `userId`, and calls Gmail over HTTPS. This selects the authenticated user's own mailbox, avoiding MCP 2.4.0's fallback to an invalid label when no email is stored. FastAgent returns the tool result to the model until it produces its answer.

For new mail, the requested sequence is `createGmailDraft` then `sendGmailDraft`, with a separate approval for each. Existing drafts should be read with `readGmailDraft` before sending. The permission hook checks each tool call; it does not independently reconstruct or compare message contents across calls, so inspect the displayed arguments before approving.

## Ownership

| Responsibility | Owner |
| --- | --- |
| MCP framing, lifecycle, tool discovery, schema forwarding | FastAgent and its MCP SDK |
| Model calls and the model → tool → model loop | FastAgent |
| Account authentication, Gmail queries, draft/send APIs | Google Workspace MCP |
| Selected tools, selected account, local write approval | This small application |

There is no FastAPI layer, local mailbox index, custom transport fallback, manual query planner, or DSPy optimizer. Live Gmail search replaces the old indexed-search path; it is not equivalent to exhaustive offline RAG.
