"""HTTP contract tests. Model/MCP/network substitutions are test doubles only."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from multi_agent_server import create_app


class AgentDouble:
    """Test double for FastAgent's send and clear operations."""

    def __init__(self):
        self.calls = []
        self.reply = "Completed"
        self.cleared = False

    async def send(self, message):
        self.calls.append(message)
        return self.reply

    def clear(self):
        self.cleared = True


@pytest.fixture
def fast():
    # Test double: only the FastAgent settings consumed by the HTTP adapter.
    return SimpleNamespace(
        config={
            "default_model": "test-model",
            "orchestrator": {
                "ui_timeout": 7,
                "timeout": 30,
            },
        }
    )


@pytest.fixture
def runtime():
    # Test double for AgentApp's named agents and registry.
    agents = {name: AgentDouble() for name in ("orchestrator", "filesystem", "gmail")}
    return SimpleNamespace(**agents, registered_agents=lambda: agents, closed=False)


@pytest.fixture
def app(fast, runtime, monkeypatch):
    @asynccontextmanager
    async def session(settings):
        # Test double: exercise HTTP lifespan without starting MCP processes.
        try:
            yield runtime
        finally:
            runtime.closed = True

    monkeypatch.setattr("multi_agent_server.agent_session", session)
    return create_app(fast)


def test_chat_ui_and_openapi(app):
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert "<strong>test-model</strong>" in page.text
        assert "Filesystem · Gmail" in page.text
        assert "Number(7000)" in page.text
        assert client.get("/docs").status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert set(paths) == {"/", "/api/chat"}
        assert paths["/api/chat"]["post"]["requestBody"]


def test_each_turn_sends_only_one_message(app, runtime):
    with TestClient(app) as client:
        for message in ("Remember 42", "What was the number?"):
            response = client.post("/api/chat", json={"message": message})
            assert response.status_code == 200
            assert response.json() == {"reply": "Completed"}
    assert runtime.orchestrator.calls == ["Remember 42", "What was the number?"]
    assert not any(agent.cleared for agent in runtime.registered_agents().values())


def test_clear_chat_clears_all_agents(app, runtime):
    with TestClient(app) as client:
        assert client.delete("/api/chat").status_code == 204
    assert all(agent.cleared for agent in runtime.registered_agents().values())


@pytest.mark.parametrize(
    "body",
    [
        "{",
        "null",
        "{}",
        '{"message":""}',
        '{"message":"   "}',
        '{"message":123}',
        '{"history":[{"role":"user","content":"Hi"}]}',
    ],
)
def test_invalid_input_never_reaches_an_agent(app, runtime, body):
    with TestClient(app) as client:
        response = client.post(
            "/api/chat", content=body, headers={"Content-Type": "application/json"}
        )
    assert response.status_code == 422
    assert response.json()["detail"]
    assert runtime.orchestrator.calls == []


def test_runtime_failure_preserves_browser_error_contract(app, runtime):
    async def send(message):
        # Test double: a failed model call without external access.
        raise RuntimeError("Ollama unavailable")

    runtime.orchestrator.send = send
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": "Hi"})
    assert response.status_code == 500
    assert response.json() == {"error": "Ollama unavailable"}


def test_empty_reply_is_not_reported_as_success(app, runtime):
    runtime.orchestrator.reply = ""
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": "Hi"})
    assert response.status_code == 502


def test_lifespan_closes_framework_session(app, runtime):
    with TestClient(app):
        assert runtime.closed is False
    assert runtime.closed is True


def test_chat_timeout_releases_request(app, fast, runtime):
    fast.config["orchestrator"]["timeout"] = 0.01

    async def send(message):
        # Test double: an async call that outlasts the configured request timeout.
        await asyncio.sleep(10)

    runtime.orchestrator.send = send
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": "Hi"})
    assert response.status_code == 504
    assert response.json() == {"error": "Chat turn timed out."}
