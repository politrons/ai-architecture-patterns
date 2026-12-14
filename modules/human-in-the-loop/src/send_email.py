"""Single-agent Human-in-the-Loop demo with local Ollama and Gmail MCP."""

import asyncio
import re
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
        tools={"gmail": ["createGmailDraft"]},
        skills=[],
        resources={},
        prompts={},
        request_params=RequestParams(
            tool_result_mode="passthrough",
            parallel_tool_calls=False,
            max_iterations=1,
            metadata={"reasoning_effort": "none"},
        ),
        instruction=f"""Propose one plain-text email using createGmailDraft exactly once.
Use only account={account!r}, delegateFor="me", to, subject and body. Omit optional fields.
If the recipient or message is missing, ask for it. Never claim delivery.""",
    )
    async def gmail():
        """Propose an email for human review."""

    return fast


async def send_email(gmail, account: str, prompt: str) -> str:
    approval = EmailApproval(account)
    gmail.tool_runner_hooks = ToolRunnerHooks(
        before_tool_call=approval.before_tool_call
    )
    result = await gmail.send(prompt)
    if not approval.approved:
        return "No email sent."

    # Only send the new draft returned by Gmail MCP, never a model-supplied ID.
    draft = re.search(r"^Draft ID: ([\w-]+)$", result, re.MULTILINE)
    if not result.startswith("Successfully created draft email.\n") or not draft:
        return "Draft creation could not be confirmed. No send attempted."
    sent = await gmail.call_tool(
        "gmail__sendGmailDraft",
        {"account": account, "delegateFor": "me", "draftId": draft.group(1)},
    )
    if sent.isError or not sent.content:
        return "Send failed. Check Gmail before retrying."
    return sent.content[0].text


async def main() -> None:
    fast = create_agent()
    prompt = input("What email would you like to send? ")
    async with fast.run() as app:
        print(await send_email(app.gmail, fast.config["gmail_account"], prompt))


if __name__ == "__main__":
    asyncio.run(main())
