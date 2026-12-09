#!/usr/bin/env python3
"""HTTP chat server for local 3-agent orchestration with Ollama + Gmail MCP."""

from __future__ import annotations

import argparse
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from filesystem_sandbox import FilesystemSandbox
from multi_agent_runtime import FilesystemAgent, GmailAgent, GmailMcpGateway, OrchestratorAgent
from ollama_local import OllamaLocalClient

BASE_DIR = Path(__file__).resolve().parent
HTML_TEMPLATE_PATH = BASE_DIR / "chat_ui.html"


def _load_env_file(path: str = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key:
            os.environ.setdefault(key, value)


def render_html_page(model_name: str, request_timeout_ms: int) -> str:
    try:
        template = HTML_TEMPLATE_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Cannot read HTML template at {HTML_TEMPLATE_PATH}: {exc}") from exc
    html = template.replace("Local Gemma 4 Code Chat", "Local Multi-Agent Orchestrator")
    html = html.replace("__MODEL__", model_name)
    return html.replace("__REQUEST_TIMEOUT_MS__", str(request_timeout_ms))


class ChatHandler(BaseHTTPRequestHandler):
    model_name = "qwen3-coder:30b"
    ollama_base_url = "http://127.0.0.1:11434"
    ollama_timeout_s = 300
    ui_timeout_s = 0
    ollama_num_predict = 512
    mcp_server_command = "npx -y google-workspace-mcp serve"
    mcp_account = ""
    workdir = str(Path.cwd())
    ollama_client: OllamaLocalClient | None = None
    orchestrator: OrchestratorAgent | None = None
    fs_sandbox: FilesystemSandbox | None = None
    fs_lock = threading.Lock()

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, status: int, html: str) -> None:
        data = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            if self.ollama_client is None:
                self._send_json(500, {"error": "Ollama client not configured"})
                return
            ok, error = self.ollama_client.check_health(timeout_s=3)
            payload: dict[str, Any] = {
                "ok": True,
                "mode": "multi-agent",
                "model": self.model_name,
                "ollama_base_url": self.ollama_base_url,
                "ollama_reachable": ok,
                "request_timeout_s": self.ollama_timeout_s,
                "ui_timeout_s": self.ui_timeout_s,
                "ollama_num_predict": self.ollama_num_predict,
                "workdir": self.workdir,
                "mcp_server_command": self.mcp_server_command,
                "mcp_account": self.mcp_account,
            }
            if error:
                payload["ollama_error"] = error
            self._send_json(200, payload)
            return

        if self.path != "/":
            self._send_html(404, "<h1>404</h1>")
            return
        try:
            html = render_html_page(
                self.model_name,
                request_timeout_ms=max(0, int(self.ui_timeout_s * 1000)),
            )
        except RuntimeError as exc:
            self._send_html(500, f"<h1>500</h1><pre>{exc}</pre>")
            return
        self._send_html(200, html)

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/chat":
            self._send_json(404, {"error": "Not found"})
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(content_length).decode("utf-8")
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON"})
            return

        history = payload.get("history", [])
        if not isinstance(history, list):
            self._send_json(400, {"error": "`history` must be a list"})
            return
        if not history:
            self._send_json(400, {"error": "No messages to process"})
            return

        if self.orchestrator is None:
            self._send_json(500, {"error": "Orchestrator not configured"})
            return

        try:
            reply = self.orchestrator.run(history)
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": str(exc)})
            return

        self._send_json(200, {"reply": reply})

    def log_message(self, fmt: str, *args: Any) -> None:
        return


def main() -> None:
    _load_env_file(os.environ.get("ENV_FILE", ".env"))

    parser = argparse.ArgumentParser(description="Local multi-agent orchestration chat (Ollama + Gmail MCP)")
    parser.add_argument("--host", default=os.environ.get("CHAT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CHAT_PORT", "8787")))
    parser.add_argument(
        "--model",
        default=os.environ.get("CHAT_MODEL", "qwen3-coder:30b"),
        help="Ollama model tag (default: qwen3-coder:30b)",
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
        help="Timeout in seconds for each model response",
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
        default=int(os.environ.get("CHAT_NUM_PREDICT", "512")),
        help="Max generated tokens per Ollama call",
    )
    parser.add_argument(
        "--workdir",
        default=os.environ.get("CHAT_WORKDIR", str(Path.cwd())),
        help="Filesystem workdir used by filesystem agent",
    )
    parser.add_argument(
        "--mcp-server-command",
        default=os.environ.get("MCP_SERVER_COMMAND", "npx -y google-workspace-mcp serve"),
        help="Command used to launch Gmail MCP server",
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
    args = parser.parse_args()

    workdir = Path(args.workdir).expanduser()
    if not workdir.is_absolute():
        workdir = (Path.cwd() / workdir).resolve(strict=False)

    ollama_client = OllamaLocalClient(
        base_url=args.ollama,
        model=args.model,
        timeout_s=args.timeout,
        num_predict=args.num_predict,
    )
    fs_sandbox = FilesystemSandbox(workdir)
    fs_lock = threading.Lock()

    filesystem_agent = FilesystemAgent(
        ollama_client=ollama_client,
        filesystem=fs_sandbox,
        fs_lock=fs_lock,
    )
    gmail_gateway = GmailMcpGateway(
        mcp_server_command=args.mcp_server_command,
        mcp_account=args.mcp_account,
        startup_timeout_s=args.mcp_startup_timeout,
        request_timeout_s=args.mcp_request_timeout,
        default_attachment_root=fs_sandbox.root,
    )
    gmail_agent = GmailAgent(
        ollama_client=ollama_client,
        gateway=gmail_gateway,
    )
    orchestrator = OrchestratorAgent(
        ollama_client=ollama_client,
        filesystem_agent=filesystem_agent,
        gmail_agent=gmail_agent,
        workdir=fs_sandbox.root,
    )

    ChatHandler.model_name = args.model
    ChatHandler.ollama_base_url = args.ollama
    ChatHandler.ollama_timeout_s = args.timeout
    ChatHandler.ui_timeout_s = args.ui_timeout
    ChatHandler.ollama_num_predict = args.num_predict
    ChatHandler.mcp_server_command = args.mcp_server_command
    ChatHandler.mcp_account = args.mcp_account
    ChatHandler.workdir = str(fs_sandbox.root)
    ChatHandler.ollama_client = ollama_client
    ChatHandler.orchestrator = orchestrator
    ChatHandler.fs_sandbox = fs_sandbox
    ChatHandler.fs_lock = fs_lock

    server = ThreadingHTTPServer((args.host, args.port), ChatHandler)
    print(f"Local multi-agent chat on http://{args.host}:{args.port}")
    print(f"Model: {args.model}")
    print(f"Ollama: {args.ollama}")
    print(f"Ollama timeout per call: {args.timeout}s")
    print(f"Ollama max tokens per call: {args.num_predict}")
    print(f"Browser request timeout: {'disabled' if args.ui_timeout <= 0 else str(args.ui_timeout) + 's'}")
    print(f"Filesystem workdir: {fs_sandbox.root}")
    print(f"Gmail MCP command: {args.mcp_server_command}")
    print(f"Gmail MCP account: {args.mcp_account or '(auto/none)'}")
    server.serve_forever()


if __name__ == "__main__":
    main()
