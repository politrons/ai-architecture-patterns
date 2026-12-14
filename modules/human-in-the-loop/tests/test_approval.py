"""Exercise the real approval hook with test doubles for Gmail and the terminal."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fast_agent.types import PromptMessageExtended
from mcp.types import CallToolRequest, CallToolRequestParams

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from send_email import send_email

EMAIL = {
    "account": "work",
    "delegateFor": "me",
    "to": "demo@example.invalid",
    "subject": "Test",
    "body": "Hello",
}
DRAFT = "Successfully created draft email.\n\nTo: demo@example.invalid\nSubject: Test\nDraft ID: r-123\n"


def proposal(name="gmail__createGmailDraft", **changes):
    call = CallToolRequest(
        params=CallToolRequestParams(name=name, arguments=EMAIL | changes)
    )
    return PromptMessageExtended(role="assistant", tool_calls={"1": call})


class GmailDouble:
    """Test double for FastAgent dispatch and both Gmail MCP writes."""

    def __init__(self):
        self.message = proposal()
        self.create = AsyncMock(return_value=DRAFT)
        self.call_tool = AsyncMock(
            return_value=SimpleNamespace(
                isError=False, content=[SimpleNamespace(text="Sent")]
            )
        )

    async def send(self, prompt):
        try:
            await self.tool_runner_hooks.before_tool_call(None, self.message)
        except PermissionError:
            return "Rejected"
        return await self.create()


@pytest.fixture
def gmail(monkeypatch):
    # Test double: an interactive terminal. No external servers are started.
    monkeypatch.setattr("approval.sys.stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda prompt: "APPROVE")
    return GmailDouble()


def run(gmail):
    return asyncio.run(send_email(gmail, "work", "Send the test email"))


def test_approval_sends_only_the_created_draft(gmail, capsys):
    assert run(gmail) == "Sent"
    preview = capsys.readouterr().out
    assert all(value in preview for value in EMAIL.values())
    gmail.create.assert_awaited_once()
    gmail.call_tool.assert_awaited_once_with(
        "gmail__sendGmailDraft",
        {"account": "work", "delegateFor": "me", "draftId": "r-123"},
    )


@pytest.mark.parametrize("answer", ["", "yes", "REJECT", "approve", None])
def test_no_explicit_approval_means_no_writes(gmail, monkeypatch, answer):
    monkeypatch.setattr(
        "approval.sys.stdin", SimpleNamespace(isatty=lambda: answer is not None)
    )
    monkeypatch.setattr(
        "builtins.input", lambda prompt: answer if answer is not None else "APPROVE"
    )
    assert run(gmail) == "No email sent."
    gmail.create.assert_not_awaited()
    gmail.call_tool.assert_not_awaited()


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "gmail__sendGmailDraft", "draftId": "old"},
        {"account": "other"},
        {"delegateFor": "other"},
        {"bcc": "extra@example.invalid"},
        {"isHtml": True},
        {"subject": "Test\r\nBcc: extra@example.invalid"},
        {"body": ""},
    ],
)
def test_invalid_proposal_is_blocked_even_with_approval(gmail, changes):
    gmail.message = proposal(**changes)
    run(gmail)
    gmail.create.assert_not_awaited()
    gmail.call_tool.assert_not_awaited()


def test_multiple_calls_are_blocked(gmail):
    gmail.message.tool_calls["2"] = proposal().tool_calls["1"]
    run(gmail)
    gmail.create.assert_not_awaited()
    gmail.call_tool.assert_not_awaited()


@pytest.mark.parametrize(
    "result", ["Error", "Failed\nDraft ID: old", "Successfully created draft email."]
)
def test_failed_or_unrecognized_draft_never_sends(gmail, result):
    gmail.create.return_value = result
    assert "No send attempted" in run(gmail)
    gmail.call_tool.assert_not_awaited()


def test_failed_send_is_not_retried(gmail):
    gmail.call_tool.return_value.isError = True
    assert "Send failed" in run(gmail)
    gmail.call_tool.assert_awaited_once()
