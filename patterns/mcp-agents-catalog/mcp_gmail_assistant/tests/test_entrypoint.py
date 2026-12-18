"""Test doubles only: verify permission installation before one-shot execution."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

from gmail_assistant import agent


def test_message_is_deferred_until_permissions_are_installed(monkeypatch, capsys):
    # Minimal test double for the framework lifecycle, never used by the app.
    state = {}

    class AggregatorDouble:
        def set_permission_handler(self, handler):
            state["permissions"] = handler

    async def send(message):
        assert state["permissions"].account == "test-only"
        state["message"] = message
        print("test-only response")  # FastAgent displays the response itself.
        return "test-only response"

    @asynccontextmanager
    async def run():
        assert fast.args.message is None
        yield SimpleNamespace(
            gmail=SimpleNamespace(aggregator=AggregatorDouble(), send=send)
        )

    fast = SimpleNamespace(args=SimpleNamespace(message="test-only request"), run=run)
    monkeypatch.setattr(agent, "create_agent", lambda: fast)
    monkeypatch.setenv("MCP_GMAIL_ACCOUNT", "test-only")

    asyncio.run(agent.main())

    assert state["message"] == "test-only request"
    assert capsys.readouterr().out.count("test-only response") == 1


def test_actual_factory_works_without_cli_parsing(monkeypatch):
    monkeypatch.setenv("MCP_GMAIL_ACCOUNT", "test-only")
    fast = agent.create_agent(parse_cli_args=False)
    assert fast.name == "Gmail MCP Assistant"
