"""FastAPI HTTP adapter for FastAgent and Filesystem/Gmail MCP."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path

import uvicorn
from fast_agent import FastAgent
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from agent_setup import agent_session, declare_agents

BASE_DIR = Path(__file__).resolve().parents[1]
HTML_TEMPLATE_PATH = BASE_DIR / "chat_ui.html"


class ChatRequest(BaseModel):
    message: str = Field(pattern=r"\S")


class ChatReply(BaseModel):
    reply: str


def create_app(fast: FastAgent) -> FastAPI:
    """Expose the agents without implementing another model/tool/MCP loop."""

    config = fast.config["orchestrator"]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with agent_session(fast) as agents:
            app.state.agents = agents
            app.state.chat_lock = asyncio.Lock()
            yield

    app = FastAPI(title="Local Multi-Agent Orchestrator", lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (
            HTML_TEMPLATE_PATH.read_text(encoding="utf-8")
            .replace("__REQUEST_TIMEOUT_MS__", str(max(0, config["ui_timeout"] * 1000)))
            .replace("__MODEL__", escape(fast.config["default_model"].split("?")[0]))
        )

    @app.post("/api/chat", response_model=ChatReply)
    async def chat(request: ChatRequest) -> ChatReply | JSONResponse:
        try:
            async with app.state.chat_lock, asyncio.timeout(config["timeout"]):
                reply = await app.state.agents.orchestrator.send(request.message)
        except TimeoutError:
            return JSONResponse(
                status_code=504, content={"error": "Chat turn timed out."}
            )
        except Exception as exc:  # noqa: BLE001
            return JSONResponse(status_code=500, content={"error": str(exc)})
        if not reply.strip():
            return JSONResponse(
                status_code=502, content={"error": "Model returned an empty reply."}
            )
        return ChatReply(reply=reply)

    @app.delete("/api/chat", status_code=204)
    async def clear_chat() -> None:
        async with app.state.chat_lock:
            for agent in app.state.agents.registered_agents().values():
                agent.clear()

    return app


if __name__ == "__main__":
    # Filesystem MCP resolves its YAML working directory relative to this module.
    os.chdir(BASE_DIR)
    fast = declare_agents()
    uvicorn.run(create_app(fast), **fast.config["server"])
