"""Small policy tests; terminal test doubles only, no Gmail access or sends."""

import asyncio
from types import SimpleNamespace

import pytest

from gmail_assistant.permissions import READ_TOOLS, WRITE_TOOLS, GmailPermissions


@pytest.mark.parametrize("tool", READ_TOOLS)
def test_allow_configured_account_reads(tool):
    result = asyncio.run(
        GmailPermissions("work").check_permission(
            tool, "gmail", {"account": "work", "delegateFor": "me"}
        )
    )
    assert result.allowed


@pytest.mark.parametrize(
    "server,tool,arguments",
    [
        ("drive", "searchGmail", {"account": "work", "delegateFor": "me"}),
        ("gmail", "deleteGmailMessage", {"account": "work", "delegateFor": "me"}),
        ("gmail", "searchGmail", {"account": "another-account", "delegateFor": "me"}),
        ("gmail", "searchGmail", {}),
    ],
)
def test_deny_tools_and_accounts_outside_scope(server, tool, arguments):
    result = asyncio.run(
        GmailPermissions("work").check_permission(tool, server, arguments)
    )
    assert not result.allowed


@pytest.mark.parametrize("tool", READ_TOOLS + WRITE_TOOLS)
@pytest.mark.parametrize("mailbox", [None, "", "other@example.com", "work"])
def test_deny_missing_or_other_mailbox(tool, mailbox):
    arguments = {"account": "work"}
    if mailbox is not None:
        arguments["delegateFor"] = mailbox
    result = asyncio.run(
        GmailPermissions("work").check_permission(tool, "gmail", arguments)
    )
    assert not result.allowed
    assert 'delegateFor="me"' in result.error_message


@pytest.mark.parametrize("tool", WRITE_TOOLS)
def test_deny_noninteractive_writes(monkeypatch, tool):
    # Test double: a noninteractive terminal; no MCP client is replaced.
    monkeypatch.setattr(
        "gmail_assistant.permissions.sys.stdin", SimpleNamespace(isatty=lambda: False)
    )
    result = asyncio.run(
        GmailPermissions("work").check_permission(
            tool, "gmail", {"account": "work", "delegateFor": "me"}
        )
    )
    assert not result.allowed


@pytest.mark.parametrize("tool", WRITE_TOOLS)
@pytest.mark.parametrize(
    "reply,allowed", [("APPROVE", True), ("yes", False), ("", False)]
)
def test_writes_require_exact_terminal_approval(monkeypatch, tool, reply, allowed):
    # Test doubles: terminal presence and the human's typed response.
    monkeypatch.setattr(
        "gmail_assistant.permissions.sys.stdin", SimpleNamespace(isatty=lambda: True)
    )
    monkeypatch.setattr("builtins.input", lambda prompt: reply)
    result = asyncio.run(
        GmailPermissions("work").check_permission(
            tool, "gmail", {"account": "work", "delegateFor": "me"}
        )
    )
    assert result.allowed is allowed


def test_terminal_failure_denies_write(monkeypatch):
    # Test doubles: an interactive terminal that closes before approval.
    monkeypatch.setattr(
        "gmail_assistant.permissions.sys.stdin", SimpleNamespace(isatty=lambda: True)
    )

    def closed_terminal(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", closed_terminal)
    result = asyncio.run(
        GmailPermissions("work").check_permission(
            "sendGmailDraft", "gmail", {"account": "work", "delegateFor": "me"}
        )
    )
    assert not result.allowed


def test_account_is_required():
    with pytest.raises(ValueError):
        GmailPermissions(" ")
