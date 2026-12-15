"""Single-agent Human-in-the-Loop demo with local Ollama and Gmail MCP."""

import asyncio
from email.errors import MessageError
from email.headerregistry import Address
from pathlib import Path

from fast_agent import FastAgent
from fast_agent.agents.tool_runner import ToolRunnerHooks
from fast_agent.types import RequestParams

from approval import EmailApproval

CONFIG = Path(__file__).resolve().parents[1] / "fast-agent.yaml"


def create_agent() -> FastAgent:
    fast = FastAgent(
        "Human in the loop",
        config_path=str(CONFIG),
        parse_cli_args=False,
        noenv=True,
        quiet=True,
    )
    account = fast.config["gmail_account"]
    if not isinstance(account, str) or not account.strip():
        raise ValueError("Set gmail_account in fast-agent.yaml.")

    @fast.agent(
        name="gmail",
        servers=["gmail"],
        tools={"gmail": ["createGmailDraft", "sendGmailDraft"]},
        skills=[],
        resources={},
        prompts={},
        request_params=RequestParams(
            parallel_tool_calls=False,
            metadata={"reasoning_effort": "none"},
        ),
        instruction=f"""Send one plain-text email. Use account={account!r} and delegateFor="me" for both tools.
First call createGmailDraft with to, subject and body. Omit other optional fields.
Copy the recipient address exactly, character for character.
The terminal hook handles approval. On success, call sendGmailDraft once with
the exact draftId from the Draft ID line of that result. Never use an existing draft.
Stop on rejection, missing data or error. Never retry. Report the result briefly.""",
    )
    async def gmail():
        """Propose an email for human review."""

    return fast


def recipient_from(prompt: str) -> str | None:
    """Accept one explicit mailbox in the prompt, preserving its exact spelling."""
    if prompt.count("@") != 1:
        return None
    token = next(word for word in prompt.split() if "@" in word)
    address = token[:-1] if token[-1] in ".,;:!?" else token
    if address.startswith("<") and address.endswith(">"):
        address = address[1:-1]
    try:
        mailbox = Address(addr_spec=address)
    except (ValueError, MessageError):
        return None
    labels = mailbox.domain.split(".")
    if mailbox.addr_spec != address or len(labels) < 2:
        return None
    if not all(
        label.isascii() and label.replace("-", "").isalnum() for label in labels
    ):
        return None
    return address


async def send_email(gmail, account: str, prompt: str) -> str:
    recipient = recipient_from(prompt)
    if not recipient:
        return "Include exactly one email address in your request. No email sent."

    approval = EmailApproval(account, recipient)
    gmail.tool_runner_hooks = ToolRunnerHooks(
        before_tool_call=approval.before_tool_call,
        after_tool_call=approval.after_tool_call,
    )
    await gmail.send(f"{prompt}\nExact recipient for the to field: {recipient}")
    return approval.status


async def main() -> None:
    fast = create_agent()
    prompt = input("What email would you like to send? ")
    async with fast.run() as app:
        print(await send_email(app.gmail, fast.config["gmail_account"], prompt))


if __name__ == "__main__":
    asyncio.run(main())
