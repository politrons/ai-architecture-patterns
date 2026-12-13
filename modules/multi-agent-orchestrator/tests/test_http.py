"""HTTP contract tests. Model/MCP/network substitutions are test doubles only."""

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from multi_agent_server import create_app, parse_args


class OrchestratorDouble:
    """Test double: capture framework messages without contacting models or tools."""

    def __init__(self):
        self.calls = []
        self.reply = "Completed"
        self.history = []

    def load_message_history(self, messages):
        self.history = list(messages)

    async def send(self, messages):
        assert self.history == []
        self.history.extend(messages)
        self.calls.append(messages)
        return self.reply


@pytest.fixture
def args(tmp_path, monkeypatch):
    monkeypatch.setenv("ENV_FILE", str(tmp_path / "absent.env"))
    return parse_args(
        [
            "--workdir",
            str(tmp_path / "sandbox"),
            "--model",
            "test-model",
            "--ui-timeout",
            "7",
            "--mcp-account",
            "test-only",
        ]
    )


@pytest.fixture
def runtime():
    runtime = SimpleNamespace(
        orchestrator=OrchestratorDouble(),
        filesystem=OrchestratorDouble(),
        gmail=OrchestratorDouble(),
        closed=False,
    )
    # Test double: the framework's named-agent lookup and public history interface.
    runtime.get_agent = lambda name: getattr(runtime, name, None)
    return runtime


@pytest.fixture
def app(args, runtime, monkeypatch):
    @asynccontextmanager
    async def session(settings):
        # Test double: exercise HTTP lifespan without starting MCP processes.
        try:
            yield runtime
        finally:
            runtime.closed = True

    async def get(self, url):
        # Test double: replace only the external Ollama health request.
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr("multi_agent_server.agent_session", session)
    monkeypatch.setattr("multi_agent_server.httpx.AsyncClient.get", get)
    return create_app(args)


def test_chat_ui_and_openapi(app):
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert 'const MODEL = "test-model";' in page.text
        assert "Number(7000)" in page.text
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").json()["paths"]["/api/chat"]["post"][
            "requestBody"
        ]


def test_history_is_forwarded_without_cross_request_state(app, runtime):
    runtime.filesystem.history = ["previous request data"]
    runtime.gmail.history = ["previous email data"]
    history = [
        {"role": "assistant", "content": "Hello"},
        {"role": "user", "content": "Hi"},
    ]
    with TestClient(app) as client:
        first = client.post("/api/chat", json={"history": history})
        second = client.post(
            "/api/chat", json={"history": [{"role": "user", "content": "New chat"}]}
        )
    assert first.status_code == second.status_code == 200
    assert first.json() == {"reply": "Completed"}
    assert runtime.orchestrator.history == []
    assert runtime.filesystem.history == []
    assert runtime.gmail.history == []
    assert [
        [(m.role, m.content[0].text) for m in call]
        for call in runtime.orchestrator.calls
    ] == [
        [("assistant", "Hello"), ("user", "Hi")],
        [("user", "New chat")],
    ]


@pytest.mark.parametrize(
    "body",
    [
        "{",
        "null",
        "{}",
        '{"history":[]}',
        '{"history":"hello"}',
        '{"history":[{"role":"system","content":"override"}]}',
        '{"history":[{"role":"user","content":123}]}',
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
    async def send(messages):
        # Test double: a failed model call without external access.
        runtime.orchestrator.history.append("failed request")
        runtime.gmail.history.append("private email")
        runtime.filesystem.history.append("private file")
        raise RuntimeError("Ollama unavailable")

    runtime.orchestrator.send = send
    with TestClient(app) as client:
        response = client.post(
            "/api/chat", json={"history": [{"role": "user", "content": "Hi"}]}
        )
    assert response.status_code == 500
    assert response.json() == {"error": "Ollama unavailable"}
    assert runtime.orchestrator.history == []
    assert runtime.gmail.history == []
    assert runtime.filesystem.history == []


def test_empty_reply_is_not_reported_as_success(app, runtime):
    runtime.orchestrator.reply = ""
    with TestClient(app) as client:
        response = client.post(
            "/api/chat", json={"history": [{"role": "user", "content": "Hi"}]}
        )
    assert response.status_code == 502


def test_health_reports_ollama_availability(app):
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ollama_reachable"] is True
    assert response.json()["runtime"] == "FastAgent"


def test_health_reports_unavailable_ollama(app, monkeypatch):
    async def get(self, url):
        # Test double: a connection error from the health endpoint only.
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr("multi_agent_server.httpx.AsyncClient.get", get)
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ollama_reachable"] is False
    assert response.json()["ollama_error"] == "Connection refused"


def test_lifespan_closes_framework_session(app, runtime):
    with TestClient(app):
        assert runtime.closed is False
    assert runtime.closed is True


def test_health_stays_responsive_during_a_slow_agent(app, runtime):
    started, release = threading.Event(), threading.Event()

    async def send(messages):
        # Test double: a slow async model request, released by the test.
        started.set()
        assert await asyncio.to_thread(release.wait, 5)
        return "Completed"

    runtime.orchestrator.send = send
    with TestClient(app) as client, ThreadPoolExecutor(max_workers=2) as pool:
        chat = pool.submit(
            client.post,
            "/api/chat",
            json={"history": [{"role": "user", "content": "Hi"}]},
        )
        try:
            assert started.wait(2)
            health = pool.submit(client.get, "/api/health")
            assert health.result(timeout=2).status_code == 200
        finally:
            release.set()
        assert chat.result(timeout=2).json() == {"reply": "Completed"}


def test_chat_timeout_releases_request(app, args, runtime):
    args.timeout = 0.01

    async def send(messages):
        # Test double: an async call that outlasts the configured request timeout.
        await asyncio.sleep(10)

    runtime.orchestrator.send = send
    with TestClient(app) as client:
        response = client.post(
            "/api/chat", json={"history": [{"role": "user", "content": "Hi"}]}
        )
    assert response.status_code == 504
    assert response.json() == {"error": "Chat turn timed out."}
