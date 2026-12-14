"""Exercise FastAgent's real tool loop with test doubles for Ollama, Gmail and stdin."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fast_agent.agents.tool_runner import ToolRunner
from fast_agent.types import (
    LlmStopReason,
    PromptMessageExtended,
    RequestParams,
    text_content,
)
from mcp.types import CallToolRequest, CallToolRequestParams, CallToolResult

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from send_email import send_email

MAILBOX = {"account": "work", "delegateFor": "me"}
EMAIL = MAILBOX | {"to": "demo@example.invalid", "subject": "Test", "body": "Hello"}
DRAFT = "Successfully created draft email.\n\nTo: demo@example.invalid\nSubject: Test\nDraft ID: r-123\n"
SENT = "Successfully sent draft.\n\nMessage ID: m-123\n"


def request(name="createGmailDraft", **changes):
    args = EMAIL if name == "createGmailDraft" else MAILBOX | {"draftId": "r-123"}
    call = CallToolRequest(
        params=CallToolRequestParams(name="gmail__" + name, arguments=args | changes)
    )
    return PromptMessageExtended(
        role="assistant", tool_calls={"1": call}, stop_reason=LlmStopReason.TOOL_USE
    )


def receipt(text, error=False):
    result = CallToolResult(content=[text_content(text)], isError=error)
    return PromptMessageExtended(role="user", tool_results={"1": result})


class GmailDouble:
    """Test double for the model's decisions and Gmail MCP responses."""

    def __init__(self):
        self.steps = [request(), request("sendGmailDraft")]
        self.run_tools = AsyncMock(side_effect=[receipt(DRAFT), receipt(SENT)])

    async def send(self, prompt):
        final = PromptMessageExtended(
            role="assistant",
            content=[text_content("Sent!")],
            stop_reason=LlmStopReason.END_TURN,
        )
        self._tool_runner_llm_step = AsyncMock(side_effect=[*self.steps, final])
        await ToolRunner(
            agent=self,
            messages=[],
            tools=[],
            hooks=self.tool_runner_hooks,
            request_params=RequestParams(use_history=False),
        ).until_done()

    def should_suppress_tools_for_structured_turn(self, *args):
        return False

    def should_finalize_deferred_structured_turn(self, *args):
        return False


@pytest.fixture
def gmail(monkeypatch):
    # Test double for an interactive terminal.
    monkeypatch.setattr("approval.sys.stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda prompt: "APPROVE")
    return GmailDouble()


def run(gmail, prompt="Send the test email to demo@example.invalid"):
    return asyncio.run(send_email(gmail, "work", prompt))


@pytest.mark.parametrize(
    "to",
    [
        "politrns@example.com",
        "politrons@example.com.evil",
        "politrons@example.com, extra@example.com",
    ],
)
def test_changed_recipient_is_blocked_before_review(gmail, monkeypatch, to):
    gmail.steps[0] = request(to=to)
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("Unexpected approval"))
    status = run(
        gmail,
        "send an email to politrons@example.com with subject Test and body hello dude",
    )
    assert "recipient" in status
    gmail.run_tools.assert_not_awaited()


@pytest.mark.parametrize(
    "prompt",
    [
        "Send a message to John",
        "Send to first@example.org and second@example.org",
        "Send to first@example.org,second@example.org",
        "Send to bad@@example.org",
        "Send to @example.org",
        "Send to user@example.org/path",
        "Send to <user@example.org",
        "Send to user@example.org..",
    ],
)
def test_one_explicit_recipient_is_required(gmail, prompt):
    assert "one email address" in run(gmail, prompt)
    gmail.run_tools.assert_not_awaited()


@pytest.mark.parametrize(
    "prompt",
    [
        "Send to User+test@example.com.",
        "Send to <User+test@example.com> with subject Test",
        "Send to User+test@example.com, subject Test",
    ],
)
def test_exact_address_is_preserved_in_preview(gmail, capsys, monkeypatch, prompt):
    gmail.steps[0] = request(to="User+test@example.com")
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert run(gmail, prompt) == "No email sent."
    assert '"to": "User+test@example.com"' in capsys.readouterr().out
    gmail.run_tools.assert_not_awaited()


def test_approval_allows_fastagent_to_run_both_tools(gmail, capsys):
    assert run(gmail) == "Email sent."
    preview = capsys.readouterr().out
    assert all(value in preview for value in EMAIL.values())
    assert [call.args[0] for call in gmail.run_tools.await_args_list] == gmail.steps
    assert gmail._tool_runner_llm_step.await_count == 3


@pytest.mark.parametrize("answer", ["", "yes", "REJECT", "approve", None])
def test_no_explicit_approval_means_no_writes(gmail, monkeypatch, answer):
    monkeypatch.setattr(
        "approval.sys.stdin", SimpleNamespace(isatty=lambda: answer is not None)
    )
    monkeypatch.setattr(
        "builtins.input", lambda prompt: answer if answer is not None else "APPROVE"
    )
    assert run(gmail) == "No email sent."
    gmail.run_tools.assert_not_awaited()


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "sendGmailDraft"},
        {"account": "other"},
        {"delegateFor": "other"},
        {"bcc": "extra@example.invalid"},
        {"isHtml": True},
        {"subject": "Test\r\nBcc: extra@example.invalid"},
        {"body": ""},
    ],
)
def test_invalid_proposal_is_blocked(gmail, changes):
    gmail.steps[0] = request(**changes)
    run(gmail)
    gmail.run_tools.assert_not_awaited()


def test_multiple_calls_are_blocked(gmail):
    gmail.steps[0].tool_calls["2"] = gmail.steps[1].tool_calls["1"]
    run(gmail)
    gmail.run_tools.assert_not_awaited()


@pytest.mark.parametrize(
    "second",
    [
        request(),
        request("sendGmailDraft", draftId="r-12"),
        request("sendGmailDraft", draftId="old"),
        request("sendGmailDraft", account="other"),
        request("sendGmailDraft", delegateFor="other"),
    ],
)
def test_only_the_approved_draft_can_be_sent(gmail, second):
    gmail.steps[1] = second
    assert "not confirmed" in run(gmail)
    gmail.run_tools.assert_awaited_once()


@pytest.mark.parametrize(
    "result",
    [
        receipt(DRAFT, error=True),
        receipt("Failed\nDraft ID: r-123"),
        receipt("Successfully created draft email.\n"),
    ],
)
def test_unconfirmed_creation_blocks_send(gmail, result):
    gmail.run_tools.side_effect = [result]
    assert "not confirmed" in run(gmail)
    gmail.run_tools.assert_awaited_once()


def test_failed_send_cannot_be_retried(gmail):
    gmail.steps.append(request("sendGmailDraft"))
    gmail.run_tools.side_effect = [receipt(DRAFT), receipt("Failed", error=True)]
    assert "not confirmed" in run(gmail)
    assert gmail.run_tools.await_count == 2


def test_model_cannot_claim_success_without_tools(gmail):
    gmail.steps = []
    assert run(gmail) == "No email sent."
    gmail.run_tools.assert_not_awaited()


def test_terminal_closed_during_review_blocks_writes(gmail, monkeypatch):
    def closed_terminal(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", closed_terminal)
    assert run(gmail) == "No email sent."
    gmail.run_tools.assert_not_awaited()


def test_no_success_when_gmail_does_not_confirm_send(gmail):
    gmail.run_tools.side_effect = [receipt(DRAFT), receipt("Unexpected response")]
    assert "not confirmed" in run(gmail)
