"""Opt-in integration tests with real Ollama, Gmail, and Filesystem MCP; no test doubles."""

import asyncio
import html
import os
import re
from types import SimpleNamespace

import pytest
import yaml

from agent_setup import CONFIG_PATH, agent_session, declare_agents

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.skipif(
        os.environ.get("RUN_LIVE_MCP") != "1",
        reason="Set RUN_LIVE_MCP=1 to read real Gmail and write sandbox/invoices/latest.txt",
    ),
]


def text(result):
    assert not result.isError, "A real MCP tool returned an error"
    return "\n".join(block.text for block in result.content if block.type == "text")


def normalize(value):
    """Allow the text-format normalization documented for model-constructed writes."""
    value = (
        html.unescape(value).replace("\ufeff", "").replace("’", "'").replace("‘", "'")
    )
    return " ".join(value.split())


@pytest.fixture(scope="module")
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def live(anyio_backend, tmp_path_factory):
    # Keep real email local, even when the interactive chat uses Codex.
    config = yaml.safe_load(CONFIG_PATH.read_text())
    config["default_model"] = "generic.qwen3.5:latest"
    config["generic"]["base_url"] = "http://127.0.0.1:11434/v1"
    config["orchestrator"]["ollama"]["maxTokens"] = 8192
    root = CONFIG_PATH.parent / "sandbox"
    config["mcp"]["servers"]["filesystem"]["cwd"] = str(root)
    path = tmp_path_factory.mktemp("live") / "fast-agent.yaml"
    path.write_text(yaml.safe_dump(config))
    fast = declare_agents(path)
    settings = fast.config["orchestrator"]
    async with agent_session(fast) as agents:
        yield SimpleNamespace(
            agents=agents,
            account=settings["gmail_account"],
            timeout=settings["timeout"],
            target=root / "invoices/latest.txt",
        )


async def test_latest_email_is_saved_in_sandbox(live):
    agents = live.agents
    scope = {"account": live.account, "delegateFor": "me"}
    # Independent read-only oracle: the newest message, without an invoice/subject filter.
    listing = text(
        await agents.gmail.call_tool(
            "gmail__listGmailMessages", {**scope, "maxResults": 1}
        )
    )
    match = re.search(r"\bID: ([0-9a-f]+)", listing)
    assert match, "The mailbox returned no messages"
    message_id = match.group(1)
    original = text(
        await agents.gmail.call_tool(
            "gmail__readGmailMessage",
            {**scope, "messageId": message_id, "format": "full"},
        )
    )
    subject = re.search(r"^Subject: (.+)$", original, re.MULTILINE)
    body = re.search(
        r"<untrusted-content>\n(.*?)\n</untrusted-content>", original, re.DOTALL
    )
    assert subject and body, "Gmail MCP did not return a readable subject and body"

    async with asyncio.timeout(live.timeout):
        reply = await agents.orchestrator.send(
            "Retrieve my most recent Gmail message, regardless of subject: no invoice, "
            "subject, date or label filters. Read its full body. Delegate to the filesystem "
            "worker to save its actual message ID, subject, and COMPLETE body to "
            "invoices/latest.txt. The folder name is not a Gmail filter. "
            "Do not create drafts or send mail."
        )
    names = [
        call.params.name
        for worker in (agents.orchestrator, agents.gmail, agents.filesystem)
        for message in worker.message_history
        for call in (message.tool_calls or {}).values()
    ]
    wrote_file = "filesystem__write_file" in names
    assert wrote_file, f"No Filesystem MCP write; agent reply: {reply[:400]}"
    assert live.target.is_file(), (
        "The agents did not create sandbox/invoices/latest.txt"
    )
    saved = live.target.read_text()
    correct_id = message_id in saved
    correct_subject = subject.group(1) in saved
    complete_body = normalize(body.group(1)) in normalize(saved)
    assert correct_id, "The file is not the newest Gmail message"
    assert correct_subject, "The actual message subject is missing"
    assert complete_body, "The actual message body was altered or truncated"
    assert not {"gmail__createGmailDraft", "gmail__sendGmailDraft"}.intersection(names)
    print(
        f"\nSaved latest Gmail message to {live.target} ({live.target.stat().st_size} bytes)"
    )


async def test_filesystem_agent_reads_saved_email(live):
    assert live.target.is_file(), (
        "Run the save test first or provide sandbox/invoices/latest.txt"
    )
    saved = live.target.read_bytes().decode("utf-8")
    agents = live.agents
    async with asyncio.timeout(live.timeout):
        await agents.filesystem.send(
            "Read the COMPLETE file invoices/latest.txt with Filesystem MCP read_text_file, "
            "without head or tail limits, then return only its first line. "
            "Do not access Gmail or modify any file."
        )
    calls = {
        key: call.params
        for message in agents.filesystem.message_history
        for key, call in (message.tool_calls or {}).items()
    }
    reads = [
        text(result)
        for message in agents.filesystem.message_history
        for key, result in (message.tool_results or {}).items()
        if key in calls and calls[key].name == "filesystem__read_text_file"
    ]
    assert reads, "The filesystem agent did not call the MCP read tool"
    matches_file = any(content == saved for content in reads)
    assert matches_file, "The MCP read did not return the complete file contents"
    assert not any(call.name.startswith("gmail__") for call in calls.values())
    print(f"\nFilesystem agent read and verified {live.target}")
