"""Exercise LangChain, Ollama, PostgreSQL and Filesystem MCP in a temporary sandbox."""

import sys
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from langchain.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_ollama import ChatOllama
from psycopg.conninfo import make_conninfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import filesystem_agent
import main

PROPOSAL = {"filename": "hello.txt", "text": "Hola, mundo!\nSecond line."}


@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    url = main.database_url()
    schema = f"test_{uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as db:
        db.execute(f"CREATE SCHEMA {schema}")
        try:
            scoped = make_conninfo(url, options=f"-c search_path={schema}")
            monkeypatch.setattr(main, "database_url", lambda: scoped)
            monkeypatch.chdir(tmp_path)
            directory = tmp_path / filesystem_agent.SANDBOX
            directory.mkdir()
            yield directory
        finally:
            db.execute(f"DROP SCHEMA {schema} CASCADE")


def submit(client):
    response = client.post("/requests", json=PROPOSAL)
    assert response.status_code == 202
    return response.json()


def test_restart_approve_and_cleanup(sandbox, monkeypatch):
    with TestClient(main.app) as client:
        pending = submit(client)
        assert pending == {"id": pending["id"], "status": "pending", **PROPOSAL}
        assert not list(sandbox.iterdir())

    # Test double: the saved tool call must resume without another model generation.
    async def no_inference(*args, **kwargs):
        pytest.fail("The agent asked Ollama to regenerate the approved write.")

    monkeypatch.setattr(ChatOllama, "_agenerate", no_inference)
    with TestClient(main.app) as client:
        assert client.get("/requests").json() == [pending]
        url = f"/requests/{pending['id']}/review"
        assert (
            client.post(
                url, json={"decision": "approve", "text": "changed"}
            ).status_code
            == 422
        )
        assert not list(sandbox.iterdir())
        assert (
            client.post(url, json={"decision": "approve"}).json()["status"] == "written"
        )
        assert (sandbox / "hello.txt").read_text() == PROPOSAL["text"]
        assert client.get("/requests").json() == []
        assert client.post(url, json={"decision": "approve"}).status_code == 404

    with psycopg.connect(main.database_url()) as db:
        for table in ("checkpoints", "checkpoint_writes", "checkpoint_blobs"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


def test_rejection_and_conflict(sandbox):
    with TestClient(main.app) as client:
        first, second = submit(client), submit(client)
        url = f"/requests/{first['id']}/review"
        assert (
            client.post(url, json={"decision": "reject"}).json()["status"] == "rejected"
        )
        assert not list(sandbox.iterdir())
        assert client.get("/requests").json() == [second]
        path = sandbox / "hello.txt"
        path.write_text("original")
        url = f"/requests/{second['id']}/review"
        assert client.post(url, json={"decision": "approve"}).status_code == 409
        assert path.read_text() == "original"
        assert client.get("/requests").json() == [second]
        assert client.post(url, json={"decision": "reject"}).status_code == 200
        assert client.get("/requests").json() == []


def test_invalid_paths_and_decisions(sandbox):
    with TestClient(main.app) as client:
        for name in ("../out.txt", "/tmp/out.txt", "nested/out.txt", "script.py"):
            assert (
                client.post("/requests", json=PROPOSAL | {"filename": name}).status_code
                == 422
            )
        assert client.get("/requests").json() == []
        url = f"/requests/{submit(client)['id']}/review"
        assert client.post(url, json={"decision": "yes"}).status_code == 422
        assert not list(sandbox.iterdir())


def test_symlink_cannot_redirect_a_write(sandbox):
    target = sandbox / "outside.txt"
    (sandbox / "hello.txt").symlink_to(target)
    with TestClient(main.app) as client:
        url = f"/requests/{submit(client)['id']}/review"
        assert client.post(url, json={"decision": "approve"}).status_code == 409
        assert not target.exists()


def test_reviewer_can_reject_a_misspelled_filename(sandbox, monkeypatch):
    # Test double: simulate an LLM misspelling the path in its tool call.
    async def wrong_file(*args, **kwargs):
        call = {
            "name": "write_file",
            "id": "test-call",
            "args": {"path": "helo.txt", "content": PROPOSAL["text"]},
        }
        message = AIMessage(content="", tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])

    monkeypatch.setattr(ChatOllama, "_agenerate", wrong_file)
    with TestClient(main.app) as client:
        pending = submit(client)
        assert pending["status"] == "pending"
        assert pending["filename"] == "helo.txt"
        assert client.get("/requests").json() == [pending]
        assert not list(sandbox.iterdir())

        url = f"/requests/{pending['id']}/review"
        response = client.post(url, json={"decision": "reject"})
        assert response.json() == {"id": pending["id"], "status": "rejected"}
        assert client.get("/requests").json() == []
        assert not list(sandbox.iterdir())
