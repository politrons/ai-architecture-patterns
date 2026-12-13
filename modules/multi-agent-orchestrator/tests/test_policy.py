"""Application-policy tests; terminal substitutions are explicit test doubles."""

import asyncio
from types import SimpleNamespace

import pytest
from fast_agent.types import PromptMessageExtended
from mcp.types import CallToolRequest, CallToolRequestParams

from agent_policy import GMAIL_READ_TOOLS, GMAIL_WRITE_TOOLS, GmailPolicy


@pytest.mark.parametrize(
    "name,account,allowed",
    [
        ("gmail__readGmailMessage", "work", True),
        ("gmail__readGmailMessage", "another", False),
        ("gmail__createGmailDraft", "work", False),
        ("drive__search", "work", False),
    ],
)
def test_native_tool_loop_hook_checks_delegated_tool_requests(
    monkeypatch, name, account, allowed
):
    # Test double: an unattended server terminal; no MCP request is executed.
    monkeypatch.setattr("agent_policy.sys.stdin", SimpleNamespace(isatty=lambda: False))
    message = PromptMessageExtended(
        role="assistant",
        tool_calls={
            "call-1": CallToolRequest(
                params=CallToolRequestParams(
                    name=name, arguments={"account": account, "delegateFor": "me"}
                )
            ),
        },
    )
    if allowed:
        asyncio.run(GmailPolicy("work").before_tool_call(None, message))
    else:
        with pytest.raises(PermissionError):
            asyncio.run(GmailPolicy("work").before_tool_call(None, message))


@pytest.mark.parametrize("tool", GMAIL_READ_TOOLS)
def test_allow_only_selected_mailbox_reads(tool):
    result = asyncio.run(
        GmailPolicy("work").check_permission(
            tool, "gmail", {"account": "work", "delegateFor": "me"}
        )
    )
    assert result.allowed


@pytest.mark.parametrize(
    "tool,server,arguments",
    [
        ("searchGmail", "gmail", {"account": "another", "delegateFor": "me"}),
        ("searchGmail", "gmail", {"account": "work"}),
        (
            "searchGmail",
            "gmail",
            {"account": "work", "delegateFor": "someone@example.com"},
        ),
        ("searchGmail", "other", {"account": "work", "delegateFor": "me"}),
        ("deleteGmailMessage", "gmail", {"account": "work", "delegateFor": "me"}),
    ],
)
def test_deny_other_accounts_mailboxes_and_tools(tool, server, arguments):
    assert not asyncio.run(
        GmailPolicy("work").check_permission(tool, server, arguments)
    ).allowed


@pytest.mark.parametrize("tool", GMAIL_WRITE_TOOLS)
def test_noninteractive_writes_are_denied(monkeypatch, tool):
    # Test double: a server without an interactive approval terminal.
    monkeypatch.setattr("agent_policy.sys.stdin", SimpleNamespace(isatty=lambda: False))
    assert not asyncio.run(
        GmailPolicy("work").check_permission(
            tool, "gmail", {"account": "work", "delegateFor": "me"}
        )
    ).allowed


@pytest.mark.parametrize("tool", GMAIL_WRITE_TOOLS)
@pytest.mark.parametrize("approval,allowed", [("APPROVE", True), ("yes", False)])
def test_each_write_requires_exact_approval(monkeypatch, tool, approval, allowed):
    # Test doubles: an interactive terminal and the user's typed approval.
    monkeypatch.setattr("agent_policy.sys.stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda prompt: approval)
    assert (
        asyncio.run(
            GmailPolicy("work").check_permission(
                tool, "gmail", {"account": "work", "delegateFor": "me"}
            )
        ).allowed
        is allowed
    )
