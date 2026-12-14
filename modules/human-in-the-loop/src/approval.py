"""One terminal decision for one proposed Gmail message."""

import asyncio
import json
import sys

from fast_agent.types import PromptMessageExtended


class EmailApproval:
    def __init__(self, account: str):
        self.account = account
        self.reviewed = False
        self.approved = False

    async def before_tool_call(self, runner, message: PromptMessageExtended) -> None:
        calls = list((message.tool_calls or {}).values())
        if self.reviewed:
            raise PermissionError("Only one email proposal is allowed.")
        self.reviewed = True
        if len(calls) != 1:
            raise PermissionError("Expected one proposal.")
        request = calls[0].params
        args = request.arguments or {}
        if (
            request.name != "gmail__createGmailDraft"
            or args.get("account") != self.account
            or args.get("delegateFor") != "me"
            or args.keys()
            - {"account", "delegateFor", "to", "subject", "body", "isHtml"}
            or args.get("isHtml", False) is not False
            or not all(
                isinstance(args.get(k), str) and args[k].strip()
                for k in ("to", "subject", "body")
            )
            or any(c in args[key] for key in ("to", "subject") for c in "\r\n")
        ):
            raise PermissionError(
                "Expected one plain-text email from the configured mailbox."
            )

        print(json.dumps(args, indent=2, ensure_ascii=True))
        if sys.stdin.isatty():
            try:
                answer = await asyncio.to_thread(
                    input, "Type APPROVE to create and send this email: "
                )
                self.approved = answer == "APPROVE"
            except (EOFError, OSError):
                pass
        if not self.approved:
            raise PermissionError("Email rejected. Do not retry.")
