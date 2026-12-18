"""Approve one email and restrict the agent to sending that draft once."""

import asyncio
import json
import sys

from fast_agent.agents.tool_runner import ToolRunner
from fast_agent.mcp.helpers.content_helpers import tool_result_text_for_llm
from fast_agent.types import PromptMessageExtended


class EmailApproval:
    def __init__(self, account: str, recipient: str):
        self.mailbox = {"account": account, "delegateFor": "me"}
        self.recipient = recipient
        self.draft_receipt = ""
        self.status = "No email sent."

    async def before_tool_call(
        self, runner: ToolRunner, message: PromptMessageExtended
    ) -> None:
        """Check each Gmail tool call before FastAgent executes it.

        Require human approval before creating a draft, then allow one send
        only if the mailbox and draft ID match the approved operation.
        """
        calls = list((message.tool_calls or {}).values())
        if len(calls) != 1:
            raise PermissionError("Expected one Gmail operation at a time.")

        request = calls[0].params
        args = request.arguments or {}
        if runner.iteration == 0 and request.name == "gmail__createGmailDraft":
            await self.review(args)
            self.status = "Send not confirmed. Check Gmail before retrying."
        elif runner.iteration == 1 and request.name == "gmail__sendGmailDraft":
            draft_id = args.get("draftId")
            if (
                not isinstance(draft_id, str)
                or not draft_id.strip()
                or args != self.mailbox | {"draftId": draft_id}
                or f"Draft ID: {draft_id}" not in self.draft_receipt.splitlines()
            ):
                raise PermissionError("Only the approved draft may be sent.")
        else:
            raise PermissionError("Only one draft followed by one send is allowed.")

    async def after_tool_call(
        self, runner: ToolRunner, message: PromptMessageExtended
    ) -> None:
        """Inspect the Gmail MCP result after each tool call.

        Save the creation receipt so the next call can verify the draft ID.
        Mark the email as sent only when Gmail confirms the send.
        """
        results = list((message.tool_results or {}).values())
        if len(results) != 1 or results[0].isError:
            return

        # Compare against the same text that FastAgent passes to the model.
        receipt = tool_result_text_for_llm(results[0])
        if runner.iteration == 0 and receipt.startswith(
            "Successfully created draft email.\n"
        ):
            self.draft_receipt = receipt
        elif runner.iteration == 1 and receipt.startswith("Successfully sent draft.\n"):
            self.status = "Email sent."

    async def review(self, args: dict) -> None:
        """Validate the mailbox, exact recipient and plain-text message.

        Show the proposal in the terminal and require the user to type APPROVE
        to authorize both draft creation and sending.
        """
        if args.get("to") != self.recipient:
            self.status = (
                f"Blocked: the proposed recipient does not match {self.recipient}. "
                "No draft created or email sent."
            )
            raise PermissionError("Recipient mismatch.")

        fields = {"to", "subject", "body"}
        if (
            any(args.get(k) != v for k, v in self.mailbox.items())
            or args.keys() - self.mailbox.keys() - fields - {"isHtml"}
            or args.get("isHtml", False) is not False
            or not all(isinstance(args.get(k), str) and args[k].strip() for k in fields)
            or any(args[k].splitlines() != [args[k]] for k in ("to", "subject"))
        ):
            raise PermissionError(
                "Expected a plain-text email from the configured mailbox."
            )

        print(json.dumps(args, indent=2, ensure_ascii=True))
        if not sys.stdin.isatty():
            raise PermissionError("Approval requires a terminal.")
        answer = await asyncio.to_thread(
            input, "Type APPROVE to create and send this email: "
        )
        if answer != "APPROVE":
            raise PermissionError("Email rejected. Do not retry.")
