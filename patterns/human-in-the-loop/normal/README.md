# Human-in-the-loop email with FastAgent

One Gmail agent uses local Ollama to propose an email. A person reviews the exact tool arguments in the terminal. Only `APPROVE` authorizes **both creating the draft and sending it**.

![From email request to approval or rejection](docs/architecture-flow.svg)

## Run

From `patterns/human-in-the-loop/normal`, use the repository's shared Python 3.14 environment and Node.js. If the shared environment is already installed, skip the two setup commands.

```bash
test -x ../../../.venv/bin/python || uv venv --python 3.14 ../../../.venv
uv pip install --python ../../../.venv/bin/python -r ../../../requirements.txt
ollama pull qwen3.5:latest
npx -y google-workspace-mcp@2.4.0 accounts list
```

If you need to connect Gmail, run `npx -y google-workspace-mcp@2.4.0 setup`. Set `gmail_account` in [fast-agent.yaml](fast-agent.yaml) to a local account label. OAuth credentials stay outside the repository.

```bash
../../../.venv/bin/python src/send_email.py
```

Include exactly one email address in the prompt, even if the body mentions other people. Try the rejection path first.

```text
Send a message to demo@example.invalid with subject Test and body Hello.
```

Press **Enter** at the review prompt to cancel. To try delivery, run it again with your own address. Review the recipient, subject and full body before typing `APPROVE`. A terminal is required for approval.

## How FastAgent handles the two calls

[send_email.py](src/send_email.py) registers both Gmail tools and calls `await gmail.send(prompt)` once. FastAgent returns each tool result to Ollama so the model can choose the next action.

1. The CLI takes the recipient directly from your request. When Ollama proposes `createGmailDraft`, the [before_tool_call hook](src/approval.py) checks the mailbox and compares `to` with that exact address. A single changed character blocks the call before review. Otherwise, you decide whether to proceed.
2. If you approve, FastAgent creates the draft. The `after_tool_call` hook keeps the Gmail MCP receipt. Ollama reads the receipt and requests `sendGmailDraft`.
3. Before sending, the same hook checks that the account and draft ID match the approved operation. A different draft, a batch or a retry is blocked.

Google Workspace MCP 2.4.0 returns the draft ID in text. The guard checks the full ID line in that receipt. The CLI reports success only after Gmail MCP confirms the send. If the result is uncertain, check Gmail before retrying.

## Verify

```bash
../../../.venv/bin/python -m pytest tests -q
```

The tests exercise FastAgent’s tool loop with test doubles for Ollama, the terminal and Gmail. For a separate example of reading email and saving it to disk, see [Multi-Agent Orchestrator](../../multi-agent-orchestrator/README.md).
