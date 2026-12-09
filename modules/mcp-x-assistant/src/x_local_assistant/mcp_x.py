from __future__ import annotations

import json
import queue
import re
import shlex
import subprocess
import threading
import time
from typing import Any


def _read_json_message_lsp(stream) -> dict[str, Any] | None:
    """Read one LSP-framed JSON-RPC message from a byte stream."""
    content_length = -1

    while True:
        raw_line = stream.readline()
        if raw_line == b"":
            return None
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line:
            break

        if line.lower().startswith("content-length:"):
            _, raw_len = line.split(":", 1)
            try:
                content_length = int(raw_len.strip())
            except Exception:
                content_length = -1

    if content_length <= 0:
        return None

    payload = stream.read(content_length)
    if not payload:
        return None

    try:
        decoded = json.loads(payload.decode("utf-8", errors="replace"))
    except Exception:
        return None

    if isinstance(decoded, dict):
        return decoded
    return None


class StdioMcpClient:
    """Small MCP stdio client with JSON-RPC request/response helpers."""

    def __init__(
        self,
        command: str,
        startup_timeout_s: int = 20,
        request_timeout_s: int = 45,
        stdio_protocol: str = "auto",
    ):
        self.command = (command or "").strip()
        self.startup_timeout_s = max(5, int(startup_timeout_s))
        self.request_timeout_s = max(5, int(request_timeout_s))

        protocol = (stdio_protocol or "auto").strip().lower()
        if protocol not in {"auto", "lsp", "ndjson"}:
            protocol = "auto"
        self.stdio_protocol = protocol

        self._active_stdio_protocol = "lsp"
        self._proc: subprocess.Popen[bytes] | None = None
        self._reader_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._messages: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._reader_error: Exception | None = None
        self._stderr_lines: list[str] = []
        self._next_id = 1
        self._write_lock = threading.Lock()

    def __enter__(self) -> "StdioMcpClient":
        if not self.command:
            raise ValueError("Missing MCP server command. Set --mcp-server-command or MCP_SERVER_COMMAND.")

        cmd = shlex.split(self.command)
        if not cmd:
            raise ValueError("Invalid MCP server command.")

        protocol_attempts = ["lsp", "ndjson"] if self.stdio_protocol == "auto" else [self.stdio_protocol]

        last_error: Exception | None = None
        for protocol in protocol_attempts:
            self._start_process(cmd, protocol=protocol)
            try:
                self.initialize()
                return self
            except Exception as exc:
                last_error = exc
                self._stop_process()

        if last_error is not None:
            raise last_error
        raise RuntimeError("Could not initialize MCP process.")

    def __exit__(self, exc_type, exc, tb) -> None:
        self._stop_process()

    def _start_process(self, cmd: list[str], protocol: str) -> None:
        self._active_stdio_protocol = protocol
        self._messages = queue.Queue()
        self._reader_error = None
        self._stderr_lines = []

        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        if self._proc.stdin is None or self._proc.stdout is None or self._proc.stderr is None:
            self._stop_process()
            raise RuntimeError("Could not open MCP stdio pipes.")

        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._stderr_thread = threading.Thread(target=self._stderr_loop, daemon=True)
        self._reader_thread.start()
        self._stderr_thread.start()

    def _stop_process(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return

        try:
            proc.terminate()
        except Exception:
            pass

        try:
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def _stderr_loop(self) -> None:
        proc = self._proc
        if proc is None or proc.stderr is None:
            return

        while True:
            line = proc.stderr.readline()
            if line == b"":
                break
            text = line.decode("utf-8", errors="replace").rstrip()
            if text:
                self._stderr_lines.append(text)
                if len(self._stderr_lines) > 120:
                    self._stderr_lines = self._stderr_lines[-120:]

    def _reader_loop(self) -> None:
        try:
            proc = self._proc
            if proc is None or proc.stdout is None:
                return

            if self._active_stdio_protocol == "ndjson":
                while True:
                    raw_line = proc.stdout.readline()
                    if raw_line == b"":
                        break
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        decoded = json.loads(line)
                    except Exception:
                        continue
                    if isinstance(decoded, dict):
                        self._messages.put(decoded)
                return

            while True:
                msg = _read_json_message_lsp(proc.stdout)
                if msg is None:
                    break
                self._messages.put(msg)
        except Exception as exc:
            self._reader_error = exc
        finally:
            self._messages.put(None)

    def _send_message(self, payload: dict[str, Any]) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise RuntimeError("MCP process is not available.")

        raw = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        with self._write_lock:
            if self._active_stdio_protocol == "ndjson":
                proc.stdin.write(raw + b"\n")
            else:
                header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
                proc.stdin.write(header)
                proc.stdin.write(raw)
            proc.stdin.flush()

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._send_message(payload)

    def request(self, method: str, params: dict[str, Any] | None = None, timeout_s: int | None = None) -> dict[str, Any]:
        request_id = self._next_id
        self._next_id += 1

        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        self._send_message(payload)

        timeout_value = self.request_timeout_s if timeout_s is None else max(1, int(timeout_s))
        deadline = time.monotonic() + timeout_value

        while time.monotonic() < deadline:
            if self._reader_error is not None:
                raise RuntimeError(f"MCP reader failed: {self._reader_error}") from self._reader_error

            remaining = max(0.1, deadline - time.monotonic())
            try:
                msg = self._messages.get(timeout=remaining)
            except queue.Empty:
                continue

            if msg is None:
                break

            msg_id = msg.get("id")
            if msg_id is None or str(msg_id) != str(request_id):
                continue

            if "error" in msg and isinstance(msg["error"], dict):
                error = msg["error"]
                code = error.get("code")
                message = str(error.get("message", "Unknown MCP error")).strip()
                stderr_tail = "\n".join(self._stderr_lines[-10:]).strip()
                if stderr_tail:
                    message = f"{message}\nMCP stderr:\n{stderr_tail}"
                raise RuntimeError(f"MCP request '{method}' failed (code={code}): {message}")

            result = msg.get("result")
            if isinstance(result, dict):
                return result
            return {"value": result}

        stderr_tail = "\n".join(self._stderr_lines[-10:]).strip()
        if stderr_tail:
            raise TimeoutError(f"MCP request timeout for '{method}'.\nMCP stderr:\n{stderr_tail}")
        raise TimeoutError(f"MCP request timeout for '{method}'.")

    def initialize(self) -> None:
        self.request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "genaix-x-local-assistant", "version": "0.1.0"},
            },
            timeout_s=self.startup_timeout_s,
        )
        self.notify("notifications/initialized", {})

    def list_tools(self) -> list[str]:
        result = self.request("tools/list", {})
        tools = result.get("tools")
        if not isinstance(tools, list):
            return []

        out: list[str] = []
        for row in tools:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name", "")).strip()
            if name:
                out.append(name)
        return out

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.request("tools/call", {"name": name, "arguments": arguments})


def normalize_tool_name(name: str) -> str:
    """Normalize tool names for fuzzy alias matching."""
    return re.sub(r"[^a-z0-9]", "", (name or "").strip().lower())


def resolve_tool_name(available_tools: list[str], aliases: list[str]) -> str | None:
    """Resolve a tool by exact case-insensitive match and normalized aliases."""
    if not available_tools:
        return None

    by_lower = {name.lower(): name for name in available_tools}
    by_norm = {normalize_tool_name(name): name for name in available_tools}

    for alias in aliases:
        raw = (alias or "").strip()
        if not raw:
            continue
        lower = raw.lower()
        if lower in by_lower:
            return by_lower[lower]
        norm = normalize_tool_name(raw)
        if norm in by_norm:
            return by_norm[norm]

    return None


def call_tool_with_candidates(
    client: StdioMcpClient,
    tool_name: str,
    argument_candidates: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Try argument candidates until one succeeds."""
    last_error: Exception | None = None
    for args in argument_candidates:
        try:
            result = client.call_tool(tool_name, args)
            return result, args
        except Exception as exc:
            last_error = exc

    if last_error is None:
        raise RuntimeError(f"No argument candidates defined for tool '{tool_name}'.")
    raise RuntimeError(f"Could not call MCP tool '{tool_name}' with available arguments: {last_error}") from last_error


def _extract_json_from_text(text: str) -> Any | None:
    """Parse text as JSON, including object/array slices embedded in prose."""
    raw = (text or "").strip()
    if not raw:
        return None

    try:
        return json.loads(raw)
    except Exception:
        pass

    first_obj = raw.find("{")
    last_obj = raw.rfind("}")
    if first_obj >= 0 and last_obj > first_obj:
        try:
            return json.loads(raw[first_obj : last_obj + 1])
        except Exception:
            pass

    first_arr = raw.find("[")
    last_arr = raw.rfind("]")
    if first_arr >= 0 and last_arr > first_arr:
        try:
            return json.loads(raw[first_arr : last_arr + 1])
        except Exception:
            pass

    return None


def _as_text(value: Any) -> str:
    """Convert scalar values and lists into a compact text representation."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value).strip()
    if isinstance(value, list):
        return ", ".join([_as_text(v) for v in value if _as_text(v)]).strip()
    return ""


def extract_payloads(result: dict[str, Any]) -> list[Any]:
    """Collect structured payload candidates from MCP tool result."""
    payloads: list[Any] = []

    structured = result.get("structuredContent")
    if structured is not None:
        payloads.append(structured)

    content = result.get("content")
    if isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                continue
            for key in ("json", "data"):
                value = block.get(key)
                if value is not None:
                    payloads.append(value)
            text = _as_text(block.get("text"))
            if text:
                parsed = _extract_json_from_text(text)
                if parsed is not None:
                    payloads.append(parsed)

    if not payloads:
        value = result.get("value")
        if value is not None:
            payloads.append(value)

    return payloads


def walk_dicts(payload: Any) -> list[dict[str, Any]]:
    """Collect all dict nodes recursively from a payload."""
    out: list[dict[str, Any]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            out.append(node)
            for child in node.values():
                _walk(child)
            return
        if isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(payload)
    return out
