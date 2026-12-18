"""Application policy only: account scope and explicit approval for Gmail writes."""

import asyncio
import json
import sys

from fast_agent.mcp.tool_permission_handler import ToolPermissionResult

READ_TOOLS = ("listGmailMessages", "searchGmail", "readGmailMessage", "readGmailDraft")
WRITE_TOOLS = ("createGmailDraft", "sendGmailDraft")
GMAIL_TOOLS = READ_TOOLS + WRITE_TOOLS


class GmailPermissions:
    """FastAgent's permission hook; never implements or forwards MCP requests."""

    def __init__(self, account: str) -> None:
        if not account.strip():
            raise ValueError("A configured Gmail account is required.")
        self.account = account.strip()

    async def check_permission(
        self,
        tool_name: str,
        server_name: str,
        arguments: dict | None = None,
        tool_use_id: str | None = None,
    ) -> ToolPermissionResult:
        arguments = arguments or {}
        if server_name != "gmail" or tool_name not in GMAIL_TOOLS:
            return ToolPermissionResult.deny(
                "Tool is outside this assistant's Gmail allowlist."
            )
        if arguments.get("account") != self.account:
            return ToolPermissionResult.deny(
                "Only the configured Gmail account is permitted."
            )
        if arguments.get("delegateFor") != "me":
            return ToolPermissionResult.deny(
                'Set delegateFor="me" to use the authenticated user\'s own mailbox.'
            )
        if tool_name in READ_TOOLS:
            return ToolPermissionResult.allow()
        if not sys.stdin.isatty():
            return ToolPermissionResult.deny(
                "Gmail writes require approval in an interactive terminal."
            )

        details = json.dumps(arguments, ensure_ascii=True, indent=2)
        prompt = (
            f"\nApprove Gmail write: {tool_name}\n{details}\nType APPROVE to execute: "
        )
        try:
            approval = await asyncio.to_thread(input, prompt)
        except (EOFError, OSError):
            return ToolPermissionResult.deny(
                "No terminal approval was available; Gmail write blocked."
            )
        if approval.strip() != "APPROVE":
            return ToolPermissionResult.deny(
                "Gmail write was not approved; do not retry."
            )
        return ToolPermissionResult.allow()
