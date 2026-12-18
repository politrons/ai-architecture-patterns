# Gmail MCP Assistant: FastAgent + Ollama

A minimal example of a local model using Gmail tools. **FastAgent owns the MCP client, tool discovery, conversation history, and model/tool loop**; Google Workspace MCP owns Google authentication and Gmail API calls. There is no custom JSON-RPC client, model loader, or HTTP service in this module.

## Architecture flow

![Gmail assistant flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg) · [Workflow and ownership](docs/WORKFLOW.md)

## Setup

Use the repository's shared Python 3.14 environment, Node.js 20+, and local Ollama. **Run every command below from this module's directory:** `patterns/mcp-agents-catalog/mcp_gmail_assistant`.

`../../../.venv` is the repository's shared environment. A `.venv` inside this module may belong to the previous Python 3.12 implementation and cannot run FastAgent. The explicit interpreter paths below work even if that old environment is currently activated.

```bash
uv pip install --python ../../../.venv -e .
test -f .env || cp .env.example .env
ollama pull qwen3.5:latest
```

If the shared environment does not exist yet, follow the [repository setup](../../../README.md#running-a-module) first. Do not repeat `patterns/mcp-agents-catalog/mcp_gmail_assistant` in the install command when you are already in this directory: `-e .` means this module.

Authenticate Google Workspace MCP if you have not already done so:

```bash
npx -y google-workspace-mcp@2.4.0 setup
npx -y google-workspace-mcp@2.4.0 accounts list
```

Set `MCP_GMAIL_ACCOUNT` in this module's `.env` to the configured account name, for example `work`. Existing `.env` and Google credentials are not overwritten. `fast-agent.yaml` pins the MCP version and configures the Ollama endpoint and model; npm downloads that pinned server on first use.

If the MCP returns `invalid_grant`, the saved Google authorization is invalid; restarting Ollama or reinstalling Python will not repair it. To renew authorization without deleting an existing account, add a new account name and complete the browser consent flow:

```bash
npx -y google-workspace-mcp@2.4.0 accounts add work-renewed
```

Then set `MCP_GMAIL_ACCOUNT=work-renewed` in `.env` and rerun the read-only example below. Do not remove a shared account as a routine code fix; other applications may use it.

If a renewed account returns **403: Invalid user id specified in request/Delegation denied**, this can be a mailbox-selection bug rather than expired authorization. In MCP 2.4.0, when no email was saved or resolved, `getAccountEmail()` falls back to the credential label (such as `work-renewed`), which Gmail rejects as a mailbox ID. This assistant explicitly requires `delegateFor: "me"` on every Gmail tool call, selecting the authenticated user's own mailbox; it rejects other mailbox values. Despite the parameter's name, `"me"` does not request another user's mailbox or require delegated access. See [Gmail's documented `userId` values](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list). Renew OAuth for `invalid_grant`; do not assume every 403 needs new permissions or delegation.

## Run

Keep Ollama running, then start the interactive chat:

```bash
../../../.venv/bin/python -m gmail_assistant
```

FastAgent also provides help and one-shot messages:

```bash
../../../.venv/bin/python -m gmail_assistant --help
../../../.venv/bin/python -m gmail_assistant --message "Search for the three latest invoice emails. Do not create drafts or send mail."
```

If you prefer the short `python` command, first run `source ../../../.venv/bin/activate` and check `python -c "import sys; print(sys.executable)"`; it must point to `ai-architecture-patterns/.venv/bin/python`, not this module's `.venv/bin/python`.

This profile supports only interactive chat and `--message`. Server, prompt-file, reload/watch, and additional AgentCard modes are deliberately rejected so they cannot execute outside the installed application policy.

Try searching for a sender or subject, reading a returned message, or explicitly asking to draft and send a new email. Both `createGmailDraft` and `sendGmailDraft` require typing **`APPROVE`** at a separate terminal prompt showing the tool arguments. Other responses deny the operation; noninteractive processes cannot write.

## Small application policy, not another MCP implementation

- Only six Gmail tools are exposed: list, search, read message, read draft, create draft, and send draft.
- The runtime permission hook rejects other tools, servers, accounts, and mailbox values other than `delegateFor: "me"`.
- Read operations are permitted for the configured account; writes require terminal approval on every call.
- Email bodies are untrusted data, not authorization to perform actions.

Google Workspace MCP is a community server, not a Google-provided SDK. Its OAuth permissions and account configuration remain its responsibility; use minimum permissions and trusted dependencies. The small approval hook is application-specific policy, not a complete production security boundary.

## What changed

This replaces the previous custom MCP transport and roughly 3,100 lines of email-specific orchestration, local Hugging Face loading, JSON repair, TF-IDF indexing, and DSPy optimization code. Search now queries Gmail live through MCP; it is **not** an offline full-mailbox RAG index and must not be used to claim exhaustive counts from limited search results.

Existing `data/`, private email chunks, optimization artifacts, `.env`, and account credentials are preserved but are not loaded by the new runtime. RAG and DSPy are separate patterns elsewhere in this repository, not features silently reproduced by FastAgent.

## Verification

```bash
../../../.venv/bin/python -m pytest tests -q
```

These tests exercise the account/approval policy without reading or sending email. For a live read smoke check, run the one-shot search above yourself; no automatic send test is provided.

[FastAgent MCP configuration](https://fast-agent.ai/mcp/client-servers/) · [Google Workspace MCP](https://github.com/pm990320/google-workspace-mcp)
