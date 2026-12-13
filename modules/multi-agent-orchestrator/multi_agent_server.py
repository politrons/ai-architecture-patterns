"""FastAPI HTTP adapter for FastAgent, Ollama, and Filesystem/Gmail MCP."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import httpx
import uvicorn
from dotenv import load_dotenv
from fast_agent.types import PromptMessageExtended
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from mcp.types import TextContent
from pydantic import BaseModel, Field

from agent_setup import agent_session, reset_agent_history

BASE_DIR = Path(__file__).resolve().parent
HTML_TEMPLATE_PATH = BASE_DIR / "chat_ui.html"


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    history: list[ChatMessage] = Field(min_length=1)


class ChatReply(BaseModel):
    reply: str


def render_html_page(model_name: str, request_timeout_ms: int) -> str:
    try:
        template = HTML_TEMPLATE_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(
            f"Cannot read HTML template at {HTML_TEMPLATE_PATH}: {exc}"
        ) from exc
    html = template.replace("__MODEL__", json.dumps(model_name).replace("<", "\\u003c"))
    return html.replace("__REQUEST_TIMEOUT_MS__", str(request_timeout_ms))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    load_dotenv(os.environ.get("ENV_FILE", ".env"))

    parser = argparse.ArgumentParser(
        description="Local multi-agent orchestration chat (Ollama + Gmail MCP)"
    )
    parser.add_argument("--host", default=os.environ.get("CHAT_HOST", "127.0.0.1"))
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("CHAT_PORT", "8787"))
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("CHAT_MODEL", "qwen3.5:latest"),
        help="Ollama model tag (default: qwen3.5:latest)",
    )
    parser.add_argument(
        "--ollama",
        default=os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        help="Ollama base URL (default: http://127.0.0.1:11434)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=int(os.environ.get("CHAT_TIMEOUT", "300")),
        help="Timeout in seconds for the complete chat turn",
    )
    parser.add_argument(
        "--ui-timeout",
        type=int,
        default=int(os.environ.get("CHAT_UI_TIMEOUT", "0")),
        help="Timeout in seconds for each browser chat request before client abort",
    )
    parser.add_argument(
        "--num-predict",
        type=int,
        default=int(os.environ.get("CHAT_NUM_PREDICT", "1536")),
        help="Max generated tokens per model call",
    )
    parser.add_argument(
        "--workdir",
        default=os.environ.get("CHAT_WORKDIR", "./sandbox"),
        help="Filesystem workdir used by filesystem agent",
    )
    parser.add_argument(
        "--mcp-server-command",
        default=os.environ.get("MCP_SERVER_COMMAND", ""),
        help="Optional Gmail command override; otherwise use the pinned YAML server",
    )
    parser.add_argument(
        "--mcp-account",
        default=os.environ.get("MCP_GMAIL_ACCOUNT", ""),
        help="Optional Gmail MCP account",
    )
    parser.add_argument(
        "--mcp-startup-timeout",
        type=int,
        default=int(os.environ.get("MCP_STARTUP_TIMEOUT", "45")),
        help="Seconds to wait for MCP initialize",
    )
    parser.add_argument(
        "--mcp-request-timeout",
        type=int,
        default=int(os.environ.get("MCP_REQUEST_TIMEOUT", "45")),
        help="Seconds to wait for each MCP request",
    )
    args = parser.parse_args(argv)
    args.workdir = str(Path(args.workdir).expanduser().resolve())
    args.mcp_account = args.mcp_account.strip()
    if args.timeout <= 0 or args.num_predict <= 0:
        parser.error("--timeout and --num-predict must be positive")
    return args


def create_app(args: argparse.Namespace) -> FastAPI:
    """Expose the agents without implementing another model/tool/MCP loop."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with agent_session(args) as agents, httpx.AsyncClient(timeout=3) as http:
            app.state.agents = agents
            app.state.http = http
            app.state.chat_lock = asyncio.Lock()
            yield

    app = FastAPI(title="Local Multi-Agent Orchestrator", lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return render_html_page(
            args.model, request_timeout_ms=max(0, args.ui_timeout * 1000)
        )

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        error = None
        try:
            response = await app.state.http.get(args.ollama.rstrip("/") + "/api/tags")
            response.raise_for_status()
        except httpx.HTTPError as exc:
            error = str(exc)
        payload = {
            "ok": True,
            "mode": "multi-agent",
            "model": args.model,
            "ollama_base_url": args.ollama,
            "ollama_reachable": error is None,
            "request_timeout_s": args.timeout,
            "ui_timeout_s": args.ui_timeout,
            "ollama_num_predict": args.num_predict,
            "workdir": args.workdir,
            "mcp_server_command": args.mcp_server_command,
            "mcp_account": args.mcp_account,
            "runtime": "FastAgent",
            "gmail_enabled": bool(args.mcp_account),
        }
        if error:
            payload["ollama_error"] = error
        return payload

    @app.post("/api/chat", response_model=ChatReply)
    async def chat(request: ChatRequest) -> ChatReply | JSONResponse:
        messages = [
            PromptMessageExtended(
                role=message.role,
                content=[TextContent(type="text", text=message.content)],
            )
            for message in request.history
        ]
        try:
            # Share native framework history within one turn, never across HTTP requests.
            async with app.state.chat_lock, asyncio.timeout(args.timeout):
                reset_agent_history(app.state.agents)
                try:
                    reply = await app.state.agents.orchestrator.send(messages)
                finally:
                    reset_agent_history(app.state.agents)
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

    return app


def main() -> None:
    args = parse_args()
    uvicorn.run(create_app(args), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
