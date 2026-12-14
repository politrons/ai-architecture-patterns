# Human-in-the-loop email with FastAgent

One Gmail agent uses local Ollama to propose an email. A person reviews the exact tool arguments in the terminal. Only `APPROVE` authorizes **both creating the draft and sending it**.

![From email request to approval or rejection](docs/architecture-flow.svg)

## Run

From `modules/human-in-the-loop`, use the repository's shared Python 3.14 environment and Node.js. If the shared environment is already installed, skip the two setup commands.

```bash
test -x ../../.venv/bin/python || uv venv --python 3.14 ../../.venv
uv pip install --python ../../.venv/bin/python -r ../../requirements.txt
ollama pull qwen3.5:latest
npx -y google-workspace-mcp@2.4.0 accounts list
```

If you need to connect Gmail, run `npx -y google-workspace-mcp@2.4.0 setup`. Set `gmail_account` in [fast-agent.yaml](fast-agent.yaml) to a local account label. OAuth credentials stay outside the repository.

```bash
../../.venv/bin/python src/send_email.py
```

Try the rejection path first.

```text
Send a message to demo@example.invalid with subject Test and body Hello.
```

Press **Enter** at the review prompt to cancel. To try delivery, run it again with your own address. Review the recipient, subject and full body before typing `APPROVE`. A terminal is required for approval.

## Where the pause happens

1. [send_email.py](src/send_email.py) exposes only `createGmailDraft` to the model. FastAgent calls [EmailApproval.before_tool_call](src/approval.py) before executing the proposal.
2. The hook checks the account and mailbox, validates a single plain-text email, then waits for a decision. A rejection raises `PermissionError` before any Gmail write.
3. On approval, FastAgent creates the draft. The CLI uses `sendGmailDraft` once with the draft ID returned by Google Workspace MCP 2.4.0. If the ID is missing, it stops. If sending fails, check Gmail before retrying because the draft may remain.

## Verify

```bash
../../.venv/bin/python -m pytest tests -q
```

The tests use doubles for the terminal and Gmail. For a separate example of reading email and saving it to disk, see [Multi-Agent Orchestrator](../multi-agent-orchestrator/README.md).
