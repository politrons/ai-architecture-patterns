"""Application-specific Gmail scope and write approval; transport belongs to FastAgent."""

import asyncio
import json
import sys

from fast_agent.mcp.tool_permission_handler import ToolPermissionResult

GMAIL_READ_TOOLS = (
    "listGmailMessages",
    "searchGmail",
    "readGmailMessage",
    "readGmailDraft",
)
GMAIL_WRITE_TOOLS = ("createGmailDraft", "sendGmailDraft")
FILESYSTEM_TOOLS = (
    "list_allowed_directories",
    "list_directory",
    "read_text_file",
    "write_file",
    "edit_file",
    "create_directory",
    "get_file_info",
)


class GmailPolicy:
    def __init__(self, account: str) -> None:
        self.account = account

    async def before_tool_call(self, runner, message) -> None:
        """FastAgent copies native tool hooks into delegated worker instances."""
        for request in (message.tool_calls or {}).values():
            server, _, tool = request.params.name.partition("__")
            result = await self.check_permission(tool, server, request.params.arguments)
            if not result.allowed:
                raise PermissionError(result.error_message)

    async def check_permission(
        self, tool_name, server_name, arguments=None, tool_use_id=None
    ):
        arguments = arguments or {}
        if (
            server_name != "gmail"
            or tool_name not in GMAIL_READ_TOOLS + GMAIL_WRITE_TOOLS
        ):
            return ToolPermissionResult.deny("Tool is outside the Gmail allowlist.")
        if not self.account or arguments.get("account") != self.account:
            return ToolPermissionResult.deny("Use only the configured Gmail account.")
        if arguments.get("delegateFor") != "me":
            return ToolPermissionResult.deny(
                'Set delegateFor="me" for the authenticated mailbox.'
            )
        if tool_name in GMAIL_READ_TOOLS:
            return ToolPermissionResult.allow()
        if not sys.stdin.isatty():
            return ToolPermissionResult.deny(
                "Gmail writes require approval in the server terminal."
            )
        prompt = (
            f"\nApprove {tool_name}:\n{json.dumps(arguments, ensure_ascii=True, indent=2)}"
            "\nType APPROVE to execute: "
        )
        try:
            approval = await asyncio.to_thread(input, prompt)
        except (EOFError, OSError):
            approval = ""
        if approval.strip() != "APPROVE":
            return ToolPermissionResult.deny("Gmail write refused; do not retry.")
        return ToolPermissionResult.allow()
