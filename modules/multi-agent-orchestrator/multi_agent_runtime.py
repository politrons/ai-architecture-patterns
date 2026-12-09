"""Multi-agent runtime for local Ollama orchestration (orchestrator + filesystem + Gmail)."""

from __future__ import annotations

import json
import os
import queue
import re
import shlex
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable

from filesystem_sandbox import FilesystemSandbox
from ollama_local import OllamaLocalClient

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def _mcp_trace(message: str) -> None:
    raw = str(os.environ.get("MCP_TRACE", "")).strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        timestamp = time.strftime("%H:%M:%S")
        print(f"[mcp-trace {timestamp}] {message}", flush=True)


def _parse_tool_arguments(raw_arguments: Any) -> dict[str, Any]:
    if isinstance(raw_arguments, dict):
        return raw_arguments
    if isinstance(raw_arguments, str):
        try:
            parsed = json.loads(raw_arguments)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {}
    return {}


def _extract_json_from_text(text: str) -> Any | None:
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


def _truncate_text(text: str, max_chars: int) -> str:
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    omitted = len(text) - max_chars
    return text[:max_chars] + f"\n...[truncated {omitted} chars]"


def _compact_for_model_context(
    payload: Any,
    *,
    max_depth: int = 5,
    max_items: int = 8,
    max_text_chars: int = 1400,
    _depth: int = 0,
) -> Any:
    if _depth >= max_depth:
        return "<truncated-depth>"

    if isinstance(payload, str):
        return _truncate_text(payload, max_text_chars)

    if isinstance(payload, list):
        trimmed = payload[:max_items]
        out = [
            _compact_for_model_context(
                item,
                max_depth=max_depth,
                max_items=max_items,
                max_text_chars=max_text_chars,
                _depth=_depth + 1,
            )
            for item in trimmed
        ]
        if len(payload) > max_items:
            out.append(f"...[{len(payload) - max_items} more items]")
        return out

    if isinstance(payload, dict):
        keys = list(payload.keys())
        trimmed_keys = keys[:max_items]
        out: dict[str, Any] = {}
        for key in trimmed_keys:
            out[str(key)] = _compact_for_model_context(
                payload.get(key),
                max_depth=max_depth,
                max_items=max_items,
                max_text_chars=max_text_chars,
                _depth=_depth + 1,
            )
        if len(keys) > max_items:
            out["_truncated_keys"] = len(keys) - max_items
        return out

    return payload


def _compact_tool_result_for_model(raw_text: str, *, max_chars: int = 6000) -> str:
    parsed = _extract_json_from_text(raw_text)
    if parsed is None:
        return _truncate_text(raw_text, max_chars)
    compact = _compact_for_model_context(parsed)
    serialized = json.dumps(compact, ensure_ascii=False)
    return _truncate_text(serialized, max_chars)


def _field(record: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = record.get(key)
        if value is None:
            continue
        if isinstance(value, list):
            text = ", ".join([str(item).strip() for item in value if str(item).strip()])
            if text:
                return text
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def _extract_records_from_any(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("emails", "messages", "results", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        email_like_keys = {"from", "sender", "subject", "date", "snippet", "body", "to"}
        if email_like_keys.intersection(set(payload.keys())):
            return [payload]
    return []


def _extract_records_from_tool_result(result: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    structured = result.get("structuredContent")
    records.extend(_extract_records_from_any(structured))
    if records:
        return records

    content = result.get("content")
    if not isinstance(content, list):
        return records

    for block in content:
        if not isinstance(block, dict):
            continue
        for key in ("json", "data"):
            parsed_records = _extract_records_from_any(block.get(key))
            if parsed_records:
                return parsed_records
        text = str(block.get("text", "")).strip()
        parsed = _extract_json_from_text(text)
        parsed_records = _extract_records_from_any(parsed)
        if parsed_records:
            return parsed_records
    return records


def _extract_text_from_tool_result(result: dict[str, Any]) -> str:
    blocks = result.get("content")
    if isinstance(blocks, list):
        texts: list[str] = []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            text = str(block.get("text", "")).strip()
            if text:
                texts.append(text)
        if texts:
            return "\n\n".join(texts)

    structured = result.get("structuredContent")
    if structured is not None:
        try:
            return json.dumps(structured, ensure_ascii=False, indent=2)
        except Exception:
            return str(structured)
    return json.dumps(result, ensure_ascii=False)


def _extract_draft_id_from_result(result: dict[str, Any]) -> str:
    payloads: list[Any] = [result.get("structuredContent"), result.get("content"), result]

    def _walk(node: Any) -> str:
        if isinstance(node, dict):
            for key in ("draftId", "draft_id", "id"):
                value = node.get(key)
                if isinstance(value, (str, int, float)):
                    candidate = str(value).strip()
                    if candidate:
                        return candidate
            for value in node.values():
                found = _walk(value)
                if found:
                    return found
            return ""
        if isinstance(node, list):
            for item in node:
                found = _walk(item)
                if found:
                    return found
        if isinstance(node, str):
            for pattern in [
                r"(?im)\bdraft[\s_-]*id\b\s*[:=]\s*([A-Za-z0-9._-]+)",
                r"(?im)\bid\b\s*[:=]\s*([A-Za-z0-9._-]+)",
            ]:
                match = re.search(pattern, node)
                if match:
                    candidate = str(match.group(1)).strip()
                    if candidate:
                        return candidate
        return ""

    for payload in payloads:
        found = _walk(payload)
        if found:
            return found
    return ""


def filesystem_tools_schema() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "fs_set_workdir",
                "description": "Set filesystem working directory. Absolute path required.",
                "parameters": {
                    "type": "object",
                    "properties": {"root": {"type": "string"}},
                    "required": ["root"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "fs_get_workdir",
                "description": "Return active filesystem working directory.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "fs_list_dir",
                "description": "List directory entries.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string", "default": "."}},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "fs_read_file",
                "description": "Read UTF-8 file content.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "max_chars": {"type": "integer", "default": 120000},
                    },
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "fs_write_file",
                "description": "Write UTF-8 file (overwrite).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                        "create_dirs": {"type": "boolean", "default": True},
                    },
                    "required": ["path", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "fs_append_file",
                "description": "Append UTF-8 text to file.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                        "create_dirs": {"type": "boolean", "default": True},
                    },
                    "required": ["path", "content"],
                },
            },
        },
    ]


class FilesystemAgent:
    def __init__(
        self,
        *,
        ollama_client: OllamaLocalClient,
        filesystem: FilesystemSandbox,
        fs_lock: threading.Lock,
        max_tool_rounds: int = 8,
    ) -> None:
        self.ollama_client = ollama_client
        self.filesystem = filesystem
        self.fs_lock = fs_lock
        self.max_tool_rounds = max(2, max_tool_rounds)
        self.base_root = filesystem.root

    def run(self, task: str) -> str:
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are the filesystem specialist sub-agent. "
                    "Use filesystem tools for any file action. "
                    "All paths must stay inside the configured sandbox workdir. "
                    "Do not use absolute paths like /workspace; always use relative paths. "
                    "Never invent file contents. "
                    "Never write placeholder content like 'no emails found' unless explicitly requested by user. "
                    "Return a compact JSON object with keys: "
                    "status, summary, written_files, read_files."
                ),
            },
            {"role": "user", "content": task},
        ]
        return self._chat_with_tools(messages)

    def _tool_error(self, message: str) -> str:
        return json.dumps({"status": "error", "error": str(message)}, ensure_ascii=False)

    def _normalize_rel_path(self, raw_path: Any) -> tuple[str | None, str | None]:
        if not isinstance(raw_path, str):
            return None, "Tool error: `path` must be a string."
        text = raw_path.strip()
        if not text:
            return None, "Tool error: `path` must not be empty."

        normalized = text.replace("\\", "/")
        if normalized == "/workspace":
            return ".", "Mapped '/workspace' to sandbox root."
        if normalized.startswith("/workspace/"):
            remapped = normalized[len("/workspace/") :].lstrip("/")
            return (remapped or "."), "Mapped '/workspace/...' to sandbox-relative path."

        path_obj = Path(text).expanduser()
        if path_obj.is_absolute():
            try:
                rel = path_obj.resolve(strict=False).relative_to(self.filesystem.root)
                rel_text = rel.as_posix()
                return (rel_text or "."), None
            except ValueError:
                return None, (
                    f"Tool error: absolute path outside sandbox root is not allowed: {text}. "
                    "Use a relative path."
                )
        return text, None

    def _execute_tool(self, name: str, arguments: dict[str, Any]) -> str:
        with self.fs_lock:
            try:
                if name == "fs_set_workdir":
                    root = arguments.get("root")
                    if not isinstance(root, str):
                        return self._tool_error("Tool error: `root` must be a string.")
                    root_path = Path(root)
                    if not root_path.is_absolute():
                        return self._tool_error("Tool error: `root` must be an absolute path.")
                    target_root = root_path.resolve(strict=False)
                    try:
                        target_root.relative_to(self.base_root)
                    except ValueError:
                        return self._tool_error(
                            "Tool error: `fs_set_workdir` cannot escape initial sandbox root."
                        )
                    self.filesystem.set_root(root_path)
                    return json.dumps(
                        {"status": "ok", "workdir": str(self.filesystem.root)},
                        ensure_ascii=True,
                    )

                if name == "fs_get_workdir":
                    return json.dumps({"workdir": str(self.filesystem.root)}, ensure_ascii=True)

                if name == "fs_list_dir":
                    rel_raw = arguments.get("path", ".")
                    rel, note = self._normalize_rel_path(rel_raw)
                    if rel is None:
                        return self._tool_error(note or "Tool error: invalid path.")
                    rows = self.filesystem.list_dir(rel)
                    payload: dict[str, Any] = {"status": "ok", "path": rel, "entries": rows}
                    if note:
                        payload["note"] = note
                    return json.dumps(payload, ensure_ascii=True)

                if name == "fs_read_file":
                    rel_raw = arguments.get("path")
                    max_chars = arguments.get("max_chars", 120_000)
                    rel, note = self._normalize_rel_path(rel_raw)
                    if rel is None:
                        return self._tool_error(note or "Tool error: invalid path.")
                    if not isinstance(max_chars, int) or max_chars <= 0:
                        return self._tool_error("Tool error: `max_chars` must be a positive integer.")
                    content = self.filesystem.read_file(rel, max_chars=min(max_chars, 200_000))
                    payload = {"status": "ok", "path": rel, "content": content}
                    if note:
                        payload["note"] = note
                    return json.dumps(payload, ensure_ascii=False)

                if name == "fs_write_file":
                    rel_raw = arguments.get("path")
                    content = arguments.get("content")
                    create_dirs = arguments.get("create_dirs", True)
                    rel, note = self._normalize_rel_path(rel_raw)
                    if rel is None:
                        return self._tool_error(note or "Tool error: invalid path.")
                    if not isinstance(content, str):
                        return self._tool_error("Tool error: `content` must be a string.")
                    if not isinstance(create_dirs, bool):
                        return self._tool_error("Tool error: `create_dirs` must be a boolean.")
                    self.filesystem.write_file(rel, content, create_dirs=create_dirs)
                    absolute_path = str(self.filesystem._resolve_in_root(rel))
                    payload = {"status": "ok", "written_file": rel, "absolute_path": absolute_path}
                    if note:
                        payload["note"] = note
                    return json.dumps(payload, ensure_ascii=True)

                if name == "fs_append_file":
                    rel_raw = arguments.get("path")
                    content = arguments.get("content")
                    create_dirs = arguments.get("create_dirs", True)
                    rel, note = self._normalize_rel_path(rel_raw)
                    if rel is None:
                        return self._tool_error(note or "Tool error: invalid path.")
                    if not isinstance(content, str):
                        return self._tool_error("Tool error: `content` must be a string.")
                    if not isinstance(create_dirs, bool):
                        return self._tool_error("Tool error: `create_dirs` must be a boolean.")
                    self.filesystem.append_file(rel, content, create_dirs=create_dirs)
                    absolute_path = str(self.filesystem._resolve_in_root(rel))
                    payload = {"status": "ok", "appended_file": rel, "absolute_path": absolute_path}
                    if note:
                        payload["note"] = note
                    return json.dumps(payload, ensure_ascii=True)
            except Exception as exc:  # noqa: BLE001
                return self._tool_error(f"Tool error: {exc}")
        return self._tool_error(f"Tool error: Unknown filesystem tool '{name}'")

    def _chat_with_tools(self, messages: list[dict[str, Any]]) -> str:
        tools = filesystem_tools_schema()
        written_files: list[str] = []
        written_absolute_paths: list[str] = []
        read_files: list[dict[str, str]] = []

        def _push_unique(items: list[str], value: str) -> None:
            cleaned = value.strip()
            if cleaned and cleaned not in items:
                items.append(cleaned)

        for _ in range(self.max_tool_rounds):
            raw = self.ollama_client.chat_once(messages=messages, tools=tools)
            assistant_msg = raw.get("message")
            if not isinstance(assistant_msg, dict):
                raise RuntimeError(f"Unexpected Ollama response: {raw}")

            content = assistant_msg.get("content")
            if not isinstance(content, str):
                content = ""
            tool_calls = assistant_msg.get("tool_calls")

            outbound: dict[str, Any] = {"role": "assistant", "content": content}
            if isinstance(tool_calls, list) and tool_calls:
                outbound["tool_calls"] = tool_calls
            messages.append(outbound)

            if not isinstance(tool_calls, list) or not tool_calls:
                parsed = _extract_json_from_text(content)
                if not isinstance(parsed, dict):
                    parsed = {}
                if written_files or read_files or written_absolute_paths:
                    parsed.setdefault("status", "ok")
                    if content.strip():
                        parsed.setdefault("summary", content.strip())
                    else:
                        parsed.setdefault("summary", "Filesystem task completed.")
                    parsed.setdefault("written_files", written_files)
                    if written_absolute_paths:
                        parsed.setdefault("written_absolute_paths", written_absolute_paths)
                    if read_files:
                        parsed.setdefault("read_files", read_files)
                    return json.dumps(parsed, ensure_ascii=False)

                return content.strip() or '{"status":"ok","summary":"No filesystem action required."}'

            for call in tool_calls:
                if not isinstance(call, dict):
                    continue
                function = call.get("function")
                if not isinstance(function, dict):
                    continue
                name = function.get("name")
                if not isinstance(name, str) or not name:
                    continue
                arguments = _parse_tool_arguments(function.get("arguments", {}))
                tool_result = self._execute_tool(name, arguments)
                parsed_result = _extract_json_from_text(tool_result)
                if isinstance(parsed_result, dict):
                    written_file = parsed_result.get("written_file")
                    if isinstance(written_file, str):
                        _push_unique(written_files, written_file)
                    appended_file = parsed_result.get("appended_file")
                    if isinstance(appended_file, str):
                        _push_unique(written_files, appended_file)
                    absolute_path = parsed_result.get("absolute_path")
                    if isinstance(absolute_path, str):
                        _push_unique(written_absolute_paths, absolute_path)
                    path = parsed_result.get("path")
                    content_value = parsed_result.get("content")
                    if isinstance(path, str) and isinstance(content_value, str):
                        read_files.append({"path": path, "content": content_value})

                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": _compact_tool_result_for_model(tool_result),
                    }
                )

        raise RuntimeError("Filesystem agent reached tool loop limit.")


def _read_json_message_lsp(stream) -> dict[str, Any] | None:
    content_length = -1
    while True:
        raw_line = stream.readline()
        if raw_line == b"":
            return None
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line:
            break
        lower = line.lower()
        if lower.startswith("content-length:"):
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
    return decoded if isinstance(decoded, dict) else None


class _StdioMcpClient:
    def __init__(
        self,
        *,
        command: str,
        startup_timeout_s: int = 45,
        request_timeout_s: int = 45,
        stdio_protocol: str = "auto",
    ) -> None:
        self.command = (command or "").strip()
        self.startup_timeout_s = max(5, int(startup_timeout_s))
        self.request_timeout_s = max(5, int(request_timeout_s))
        protocol = (stdio_protocol or "auto").strip().lower()
        self.stdio_protocol = protocol if protocol in {"auto", "lsp", "ndjson"} else "auto"

        self._active_stdio_protocol = "lsp"
        self._proc: subprocess.Popen[bytes] | None = None
        self._messages: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._reader_error: Exception | None = None
        self._reader_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._stderr_lines: list[str] = []
        self._next_id = 1
        self._write_lock = threading.Lock()
        # The stdio transport and message queue are not safe for concurrent requests.
        self._request_lock = threading.Lock()

    def __enter__(self) -> _StdioMcpClient:
        if not self.command:
            raise ValueError("Missing MCP server command.")
        cmd = shlex.split(self.command)
        if not cmd:
            raise ValueError("Invalid MCP server command.")

        attempts = ["lsp", "ndjson"] if self.stdio_protocol == "auto" else [self.stdio_protocol]
        last_error: Exception | None = None
        for protocol in attempts:
            _mcp_trace(f"starting MCP process protocol={protocol} command={self.command}")
            self._start_process(cmd, protocol=protocol)
            try:
                self.initialize()
                _mcp_trace(f"MCP initialize ok protocol={protocol}")
                return self
            except Exception as exc:
                last_error = exc
                _mcp_trace(f"MCP initialize failed protocol={protocol}: {exc}")
                self._stop_process()
        if last_error is not None:
            raise last_error
        raise RuntimeError("Unable to initialize MCP process.")

    def __exit__(self, exc_type, exc, tb) -> None:
        self._stop_process()

    def _start_process(self, cmd: list[str], *, protocol: str) -> None:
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
            raise RuntimeError("Could not open MCP stdio streams.")

        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader_thread.start()
        self._stderr_thread = threading.Thread(target=self._stderr_loop, daemon=True)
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

    def _reader_loop(self) -> None:
        try:
            proc = self._proc
            if proc is None or proc.stdout is None:
                return
            if self._active_stdio_protocol == "ndjson":
                while True:
                    line = proc.stdout.readline()
                    if line == b"":
                        break
                    text = line.decode("utf-8", errors="replace").strip()
                    if not text:
                        continue
                    try:
                        decoded = json.loads(text)
                    except Exception:
                        continue
                    if isinstance(decoded, dict):
                        self._messages.put(decoded)
            else:
                while True:
                    decoded = _read_json_message_lsp(proc.stdout)
                    if decoded is None:
                        break
                    self._messages.put(decoded)
        except Exception as exc:
            self._reader_error = exc
        finally:
            self._messages.put(None)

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
                if len(self._stderr_lines) > 80:
                    self._stderr_lines = self._stderr_lines[-80:]

    def _send_message(self, payload: dict[str, Any]) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise RuntimeError("MCP process not available.")
        raw = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        with self._write_lock:
            if self._active_stdio_protocol == "ndjson":
                proc.stdin.write(raw + b"\n")
            else:
                header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
                proc.stdin.write(header)
                proc.stdin.write(raw)
            proc.stdin.flush()

    def request(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        *,
        timeout_s: int | None = None,
    ) -> dict[str, Any]:
        with self._request_lock:
            request_id = self._next_id
            self._next_id += 1

            payload: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
            if params is not None:
                payload["params"] = params
            _mcp_trace(f"request start id={request_id} method={method}")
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
                    err = msg["error"]
                    stderr_tail = "\n".join(self._stderr_lines[-10:])
                    _mcp_trace(
                        f"request error id={request_id} method={method} "
                        f"code={err.get('code')} message={err.get('message')}"
                    )
                    raise RuntimeError(
                        f"MCP request '{method}' failed (code={err.get('code')}): "
                        f"{err.get('message')}\n{stderr_tail}".strip()
                    )
                result = msg.get("result")
                _mcp_trace(f"request ok id={request_id} method={method}")
                return result if isinstance(result, dict) else {"value": result}

            stderr_tail = "\n".join(self._stderr_lines[-10:])
            if stderr_tail:
                _mcp_trace(f"request timeout id={request_id} method={method} with stderr")
                raise TimeoutError(f"MCP request timeout for '{method}'.\nMCP stderr:\n{stderr_tail}")
            _mcp_trace(f"request timeout id={request_id} method={method}")
            raise TimeoutError(f"MCP request timeout for '{method}'.")

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._send_message(payload)

    def initialize(self) -> None:
        self.request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "local-multi-agent-orchestrator", "version": "0.1.0"},
            },
            timeout_s=self.startup_timeout_s,
        )
        self.notify("notifications/initialized", {})

    def list_tools(self) -> list[dict[str, Any]]:
        result = self.request("tools/list", {})
        tools = result.get("tools")
        if not isinstance(tools, list):
            return []
        return [tool for tool in tools if isinstance(tool, dict)]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.request("tools/call", {"name": name, "arguments": arguments})


class GmailMcpGateway:
    def __init__(
        self,
        *,
        mcp_server_command: str,
        mcp_account: str = "",
        startup_timeout_s: int = 45,
        request_timeout_s: int = 45,
        default_attachment_root: Path | None = None,
    ) -> None:
        self.mcp_server_command = mcp_server_command.strip()
        self.mcp_account = mcp_account.strip()
        self.startup_timeout_s = max(5, int(startup_timeout_s))
        self.request_timeout_s = max(5, int(request_timeout_s))
        self.default_attachment_root = default_attachment_root
        self._client_lock = threading.Lock()
        self._worker_lock = threading.Lock()
        self._shared_client: _StdioMcpClient | None = None

    def _connect_client_unlocked(self) -> _StdioMcpClient:
        # Keep MCP waits bounded to avoid "infinite hang" perception in orchestrated flows.
        effective_startup_timeout = min(self.startup_timeout_s, 30)
        effective_request_timeout = min(self.request_timeout_s, 60)
        candidate = _StdioMcpClient(
            command=self.mcp_server_command,
            startup_timeout_s=effective_startup_timeout,
            request_timeout_s=effective_request_timeout,
        )
        candidate.__enter__()
        return candidate

    def _reset_client_locked(self) -> None:
        client = self._shared_client
        self._shared_client = None
        if client is None:
            return
        try:
            client.__exit__(None, None, None)
        except Exception:
            pass

    def _run_with_client(self, worker: Callable[[_StdioMcpClient], Any]) -> Any:
        last_error: Exception | None = None
        for _attempt in range(2):
            # Fast path: reuse shared client if available.
            with self._client_lock:
                shared = self._shared_client

            if shared is None:
                _mcp_trace("gateway: no shared client, creating new MCP client")
                try:
                    new_client = self._connect_client_unlocked()
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    _mcp_trace(f"gateway: client connect failed: {exc}")
                    continue
                with self._client_lock:
                    if self._shared_client is None:
                        self._shared_client = new_client
                        client = new_client
                        _mcp_trace("gateway: installed new shared MCP client")
                    else:
                        client = self._shared_client
                        try:
                            new_client.__exit__(None, None, None)
                        except Exception:
                            pass
            else:
                client = shared

            try:
                # Serialize worker use of the shared MCP client to avoid response mix-ups.
                lock_wait_s = max(5, min(120, self.request_timeout_s + 10))
                _mcp_trace(f"gateway: waiting worker lock (max {lock_wait_s}s)")
                if not self._worker_lock.acquire(timeout=lock_wait_s):
                    raise TimeoutError("Timed out waiting for Gmail MCP gateway worker lock.")
                try:
                    _mcp_trace("gateway: worker lock acquired")
                    return worker(client)
                finally:
                    self._worker_lock.release()
                    _mcp_trace("gateway: worker lock released")
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                _mcp_trace(f"gateway: worker failed: {exc}")
                with self._client_lock:
                    if self._shared_client is client:
                        self._reset_client_locked()
        if last_error is not None:
            raise last_error
        raise RuntimeError("MCP client execution failed without explicit error.")

    def close(self) -> None:
        with self._client_lock:
            self._reset_client_locked()

    def _normalize_tool_name(self, text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", text.lower())

    def _tool_candidates(
        self,
        tools: list[dict[str, Any]],
        *,
        exact: list[str],
        include_tokens: list[str],
        exclude_tokens: list[str] | None = None,
    ) -> list[str]:
        available: list[str] = []
        exclude_tokens = exclude_tokens or []

        by_normalized: dict[str, str] = {}
        for tool in tools:
            name = str(tool.get("name", "")).strip()
            if name:
                by_normalized[self._normalize_tool_name(name)] = name

        for candidate in exact:
            normalized = self._normalize_tool_name(candidate)
            resolved = by_normalized.get(normalized)
            if resolved and resolved not in available:
                available.append(resolved)

        for tool in tools:
            name = str(tool.get("name", "")).strip()
            lowered = name.lower()
            if not name:
                continue
            if include_tokens and not all(token in lowered for token in include_tokens):
                continue
            if exclude_tokens and any(token in lowered for token in exclude_tokens):
                continue
            if name not in available:
                available.append(name)

        return available

    def _with_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.mcp_account:
            return dict(payload)
        merged = dict(payload)
        merged["account"] = self.mcp_account
        return merged

    def _call_with_candidates(
        self,
        client: _StdioMcpClient,
        *,
        tool_names: list[str],
        argument_candidates: list[dict[str, Any]],
    ) -> tuple[str, dict[str, Any], dict[str, Any]]:
        last_error: Exception | None = None
        for tool_name in tool_names:
            for candidate in argument_candidates:
                payloads: list[dict[str, Any]] = [self._with_account(candidate)]
                if self.mcp_account:
                    payloads.append(dict(candidate))
                for payload in payloads:
                    try:
                        result = client.call_tool(tool_name, payload)
                        return tool_name, payload, result
                    except Exception as exc:  # noqa: BLE001
                        last_error = exc
                        continue
        if last_error is None:
            raise RuntimeError("No valid MCP tool candidates found.")
        raise RuntimeError(str(last_error)) from last_error

    def _normalize_attachment_paths(self, raw_paths: list[str]) -> list[str]:
        normalized: list[str] = []
        for raw_path in raw_paths:
            text = str(raw_path).strip()
            if not text:
                continue
            candidate = Path(text).expanduser()
            if not candidate.is_absolute() and self.default_attachment_root is not None:
                candidate = (self.default_attachment_root / candidate).resolve(strict=False)
            if candidate.exists() and candidate.is_file():
                normalized.append(str(candidate))
        deduped: list[str] = []
        seen: set[str] = set()
        for path in normalized:
            if path in seen:
                continue
            seen.add(path)
            deduped.append(path)
        return deduped

    def search_emails(self, *, query: str, max_results: int) -> dict[str, Any]:
        query_text = (query or "").strip()
        if not query_text:
            raise ValueError("Missing search query.")
        limit = min(max(1, int(max_results)), 50)

        def _worker(client: _StdioMcpClient) -> tuple[str, dict[str, Any], dict[str, Any]]:
            tools = client.list_tools()
            search_tool_names = self._tool_candidates(
                tools,
                exact=["gmail_search_emails", "searchGmail", "searchEmails"],
                include_tokens=["search"],
                exclude_tokens=["drive", "calendar", "docs", "sheet", "form", "slides"],
            )
            if not search_tool_names:
                raise RuntimeError("No Gmail search tool found in MCP server.")

            return self._call_with_candidates(
                client,
                tool_names=search_tool_names,
                argument_candidates=[
                    {"query": query_text, "max_results": limit},
                    {"query": query_text, "maxResults": limit},
                    {"query": query_text, "limit": limit},
                    {"q": query_text, "limit": limit},
                    {"query": query_text},
                ],
            )

        tool_name, used_args, result = self._run_with_client(_worker)

        raw_records = _extract_records_from_tool_result(result)
        rows: list[dict[str, Any]] = []
        for idx, record in enumerate(raw_records, start=1):
            message_id = _field(record, ("message_id", "messageId", "id", "uid")) or f"mcp-{idx}"
            rows.append(
                {
                    "message_id": message_id,
                    "subject": _field(record, ("subject", "title")),
                    "from": _field(record, ("from", "sender", "from_email")),
                    "to": _field(record, ("to", "recipients", "to_email")),
                    "date": _field(record, ("date", "internalDate", "timestamp")),
                    "snippet": _field(record, ("snippet", "preview", "body", "text", "content"))[:400],
                }
            )

        if not rows:
            return {
                "status": "no_results",
                "tool": tool_name,
                "tool_args": used_args,
                "query": query_text,
                "results": [],
                "raw_result_text": _extract_text_from_tool_result(result)[:600],
            }

        return {
            "status": "ok",
            "tool": tool_name,
            "tool_args": used_args,
            "query": query_text,
            "results": rows[:limit],
        }

    def read_email(self, *, message_id: str) -> dict[str, Any]:
        mid = (message_id or "").strip()
        if not mid:
            raise ValueError("Missing message_id.")

        def _best_email_from_records(records: list[dict[str, Any]]) -> dict[str, Any]:
            best_record: dict[str, Any] | None = None
            best_body = ""
            for record in records:
                if not isinstance(record, dict):
                    continue
                body = _field(record, ("body", "text", "content", "plainText", "snippet"))
                if len(body) > len(best_body):
                    best_body = body
                    best_record = record

            if best_record is None:
                return {
                    "message_id": mid,
                    "subject": "",
                    "from": "",
                    "to": "",
                    "date": "",
                    "body": "",
                }

            return {
                "message_id": _field(best_record, ("message_id", "messageId", "id")) or mid,
                "subject": _field(best_record, ("subject", "title")),
                "from": _field(best_record, ("from", "sender", "from_email")),
                "to": _field(best_record, ("to", "recipients", "to_email")),
                "date": _field(best_record, ("date", "internalDate", "timestamp")),
                "body": best_body,
            }

        def _worker(client: _StdioMcpClient) -> dict[str, Any]:
            tools = client.list_tools()
            read_tool_names = self._tool_candidates(
                tools,
                exact=["gmail_read_email", "readGmailEmail", "readEmail"],
                include_tokens=["read"],
                exclude_tokens=["attachment", "drive", "calendar", "docs", "sheet", "form", "slides"],
            )
            if not read_tool_names:
                read_tool_names = self._tool_candidates(
                    tools,
                    exact=["gmail_batch_read_email"],
                    include_tokens=["batch", "read", "email"],
                )
            if not read_tool_names:
                raise RuntimeError("No Gmail read tool found in MCP server.")

            tool_name, used_args, result = self._call_with_candidates(
                client,
                tool_names=read_tool_names,
                argument_candidates=[
                    {"message_id": mid},
                    {"messageId": mid},
                    {"id": mid},
                    {"ids": [mid]},
                    {"message_ids": [mid]},
                ],
            )

            records = _extract_records_from_tool_result(result)
            candidate_email = _best_email_from_records(records)
            if str(candidate_email.get("body", "")).strip():
                return {
                    "status": "ok",
                    "tool": tool_name,
                    "tool_args": used_args,
                    "email": candidate_email,
                }

            # Fallback: if single-message read has no body, try thread read tools.
            thread_tool_names = self._tool_candidates(
                tools,
                exact=["gmail_read_email_thread", "gmail_batch_read_email_threads"],
                include_tokens=["read", "thread"],
                exclude_tokens=["drive", "calendar", "docs", "sheet", "form", "slides"],
            )
            if thread_tool_names:
                try:
                    thread_tool, thread_args, thread_result = self._call_with_candidates(
                        client,
                        tool_names=thread_tool_names,
                        argument_candidates=[
                            {"id": mid},
                            {"id": mid, "id_type": "message"},
                            {"ids": [mid]},
                            {"ids": [mid], "id_type": "message"},
                        ],
                    )
                    thread_records = _extract_records_from_tool_result(thread_result)
                    thread_email = _best_email_from_records(thread_records)
                    if str(thread_email.get("body", "")).strip():
                        return {
                            "status": "ok",
                            "tool": f"{tool_name}+{thread_tool}",
                            "tool_args": {"read_args": used_args, "thread_args": thread_args},
                            "email": thread_email,
                        }
                except Exception:
                    pass

            raw_body = _extract_text_from_tool_result(result)
            if raw_body.strip():
                candidate_email["body"] = raw_body
            return {
                "status": "ok",
                "tool": tool_name,
                "tool_args": used_args,
                "email": candidate_email,
            }

        return self._run_with_client(_worker)

    def send_email(
        self,
        *,
        to: str,
        subject: str,
        body: str,
        attachment_paths: list[str],
    ) -> dict[str, Any]:
        recipient = (to or "").strip()
        if not EMAIL_REGEX.fullmatch(recipient):
            raise ValueError(f"Invalid recipient email: {to}")
        if not body.strip():
            raise ValueError("Missing body for email send.")

        normalized_attachments = self._normalize_attachment_paths(attachment_paths)

        def _worker(client: _StdioMcpClient) -> dict[str, Any]:
            tools = client.list_tools()
            direct_send_tools = self._tool_candidates(
                tools,
                exact=["gmail_send_email", "sendEmail", "sendGmailEmail", "sendGmail"],
                include_tokens=["send", "email"],
                exclude_tokens=["draft", "drive", "calendar", "docs", "sheet", "form", "slides"],
            )

            attachment_csv = ",".join(normalized_attachments)
            direct_candidates = [
                {
                    "to": recipient,
                    "subject": subject,
                    "body": body,
                    "attachment_files": attachment_csv,
                },
                {
                    "to": recipient,
                    "subject": subject,
                    "body": body,
                    "attachment_files": normalized_attachments,
                },
                {
                    "to": recipient,
                    "subject": subject,
                    "body": body,
                    "attachments": normalized_attachments,
                },
                {"to": recipient, "subject": subject, "body": body},
                {"to": [recipient], "subject": subject, "body": body},
            ]

            if direct_send_tools:
                try:
                    tool_name, used_args, result = self._call_with_candidates(
                        client,
                        tool_names=direct_send_tools,
                        argument_candidates=direct_candidates,
                    )
                    return {
                        "status": "ok",
                        "mode": "direct_send",
                        "tool": tool_name,
                        "tool_args": used_args,
                        "result_text": _extract_text_from_tool_result(result),
                        "attachments_used": normalized_attachments,
                    }
                except Exception:
                    pass

            create_draft_tools = self._tool_candidates(
                tools,
                exact=["gmail_create_draft", "createGmailDraft"],
                include_tokens=["create", "draft"],
                exclude_tokens=["drive", "calendar", "docs", "sheet", "form", "slides"],
            )
            send_draft_tools = self._tool_candidates(
                tools,
                exact=["gmail_send_draft", "sendGmailDraft"],
                include_tokens=["send", "draft"],
                exclude_tokens=["drive", "calendar", "docs", "sheet", "form", "slides"],
            )

            if not create_draft_tools or not send_draft_tools:
                raise RuntimeError("No compatible Gmail send tool found in MCP server.")

            create_tool, create_args, draft_result = self._call_with_candidates(
                client,
                tool_names=create_draft_tools,
                argument_candidates=direct_candidates,
            )
            draft_id = _extract_draft_id_from_result(draft_result)
            if not draft_id:
                raise RuntimeError(
                    f"Could not extract draft id from draft result: {_extract_text_from_tool_result(draft_result)}"
                )

            send_tool, send_args, send_result = self._call_with_candidates(
                client,
                tool_names=send_draft_tools,
                argument_candidates=[
                    {"draft_id": draft_id},
                    {"draftId": draft_id},
                    {"id": draft_id},
                ],
            )
            return {
                "status": "ok",
                "mode": "draft_send",
                "create_tool": create_tool,
                "create_args": create_args,
                "send_tool": send_tool,
                "send_args": send_args,
                "draft_id": draft_id,
                "result_text": _extract_text_from_tool_result(send_result),
                "attachments_used": normalized_attachments,
            }

        return self._run_with_client(_worker)


def gmail_tools_schema() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "gmail_search_emails",
                "description": "Search emails using Gmail MCP transport.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "max_results": {"type": "integer", "default": 5},
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "gmail_read_email",
                "description": "Read one email by message id.",
                "parameters": {
                    "type": "object",
                    "properties": {"message_id": {"type": "string"}},
                    "required": ["message_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "gmail_send_email",
                "description": "Send email, optionally with attachments.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to": {"type": "string"},
                        "subject": {"type": "string"},
                        "body": {"type": "string"},
                        "attachment_paths": {
                            "type": "array",
                            "items": {"type": "string"},
                            "default": [],
                        },
                    },
                    "required": ["to", "subject", "body"],
                },
            },
        },
    ]


class GmailAgent:
    def __init__(
        self,
        *,
        ollama_client: OllamaLocalClient,
        gateway: GmailMcpGateway,
        max_tool_rounds: int = 8,
    ) -> None:
        self.ollama_client = ollama_client
        self.gateway = gateway
        self.max_tool_rounds = max(2, max_tool_rounds)

    def run(self, task: str) -> str:
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are the Gmail specialist sub-agent. "
                    "Use Gmail tools for all email actions (search/read/send). "
                    "When user asks for latest email content, do not stop at snippets: read a concrete message_id. "
                    "Do not claim success if email body is empty. "
                    "If user asks to send attachment, include attachment_paths. "
                    "Return strict JSON with keys: status, summary, search_results, selected_email, sent_email."
                ),
            },
            {"role": "user", "content": task},
        ]
        return self._chat_with_tools(messages)

    def read_email_direct(self, message_id: str) -> dict[str, Any]:
        return self.gateway.read_email(message_id=message_id)

    def _execute_tool(self, name: str, arguments: dict[str, Any]) -> str:
        try:
            if name == "gmail_search_emails":
                query = arguments.get("query")
                if not isinstance(query, str):
                    return "Tool error: `query` must be a string."
                max_results = arguments.get("max_results", 5)
                if not isinstance(max_results, int):
                    max_results = 5
                payload = self.gateway.search_emails(query=query, max_results=max_results)
                return json.dumps(payload, ensure_ascii=False)

            if name == "gmail_read_email":
                message_id = arguments.get("message_id")
                if not isinstance(message_id, str):
                    return "Tool error: `message_id` must be a string."
                payload = self.gateway.read_email(message_id=message_id)
                return json.dumps(payload, ensure_ascii=False)

            if name == "gmail_send_email":
                to = arguments.get("to")
                subject = arguments.get("subject")
                body = arguments.get("body")
                raw_paths = arguments.get("attachment_paths", [])
                if not isinstance(to, str):
                    return "Tool error: `to` must be a string."
                if not isinstance(subject, str):
                    return "Tool error: `subject` must be a string."
                if not isinstance(body, str):
                    return "Tool error: `body` must be a string."
                if not isinstance(raw_paths, list):
                    raw_paths = []
                attachment_paths = [str(item) for item in raw_paths]
                payload = self.gateway.send_email(
                    to=to,
                    subject=subject,
                    body=body,
                    attachment_paths=attachment_paths,
                )
                return json.dumps(payload, ensure_ascii=False)

            return f"Tool error: Unknown Gmail tool '{name}'."
        except Exception as exc:  # noqa: BLE001
            return f"Tool error: {exc}"

    def _chat_with_tools(self, messages: list[dict[str, Any]]) -> str:
        tools = gmail_tools_schema()
        search_results: list[dict[str, Any]] = []
        selected_email: dict[str, Any] = {}
        sent_email: dict[str, Any] = {}

        for _ in range(self.max_tool_rounds):
            raw = self.ollama_client.chat_once(messages=messages, tools=tools)
            assistant_msg = raw.get("message")
            if not isinstance(assistant_msg, dict):
                raise RuntimeError(f"Unexpected Ollama response: {raw}")

            content = assistant_msg.get("content")
            if not isinstance(content, str):
                content = ""
            tool_calls = assistant_msg.get("tool_calls")

            outbound: dict[str, Any] = {"role": "assistant", "content": content}
            if isinstance(tool_calls, list) and tool_calls:
                outbound["tool_calls"] = tool_calls
            messages.append(outbound)

            if not isinstance(tool_calls, list) or not tool_calls:
                parsed = _extract_json_from_text(content)
                if not isinstance(parsed, dict):
                    parsed = {}
                if search_results or selected_email or sent_email:
                    parsed.setdefault("status", "ok")
                    if content.strip():
                        parsed.setdefault("summary", content.strip())
                    else:
                        parsed.setdefault("summary", "Gmail task completed.")
                    if search_results:
                        parsed.setdefault("search_results", search_results)
                    if selected_email:
                        parsed.setdefault("selected_email", selected_email)
                    if sent_email:
                        parsed.setdefault("sent_email", sent_email)
                    return json.dumps(parsed, ensure_ascii=False)
                return content.strip() or '{"status":"ok","summary":"No Gmail action required."}'

            for call in tool_calls:
                if not isinstance(call, dict):
                    continue
                function = call.get("function")
                if not isinstance(function, dict):
                    continue
                name = function.get("name")
                if not isinstance(name, str) or not name:
                    continue
                arguments = _parse_tool_arguments(function.get("arguments", {}))
                tool_result = self._execute_tool(name, arguments)
                parsed_result = _extract_json_from_text(tool_result)
                if isinstance(parsed_result, dict):
                    if name == "gmail_search_emails":
                        rows = parsed_result.get("results")
                        if isinstance(rows, list):
                            filtered_rows: list[dict[str, Any]] = []
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                message_id = str(row.get("message_id", "")).strip()
                                if not message_id:
                                    continue
                                filtered_rows.append(row)
                            search_results = filtered_rows
                    elif name == "gmail_read_email":
                        email_payload = parsed_result.get("email")
                        if isinstance(email_payload, dict):
                            selected_email = email_payload
                    elif name == "gmail_send_email":
                        sent_email = {
                            "to": arguments.get("to", ""),
                            "subject": arguments.get("subject", ""),
                            "attachments": parsed_result.get("attachments_used", []),
                            "mode": parsed_result.get("mode", ""),
                            "status": parsed_result.get("status", ""),
                        }
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": _compact_tool_result_for_model(tool_result),
                    }
                )

        raise RuntimeError("Gmail agent reached tool loop limit.")


def orchestrator_tools_schema() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "delegate_filesystem",
                "description": "Delegate one task to filesystem specialist agent.",
                "parameters": {
                    "type": "object",
                    "properties": {"task": {"type": "string"}},
                    "required": ["task"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "delegate_gmail",
                "description": "Delegate one task to Gmail specialist agent.",
                "parameters": {
                    "type": "object",
                    "properties": {"task": {"type": "string"}},
                    "required": ["task"],
                },
            },
        },
    ]


class OrchestratorAgent:
    def __init__(
        self,
        *,
        ollama_client: OllamaLocalClient,
        filesystem_agent: FilesystemAgent,
        gmail_agent: GmailAgent,
        workdir: Path,
        max_tool_rounds: int = 10,
    ) -> None:
        self.ollama_client = ollama_client
        self.filesystem_agent = filesystem_agent
        self.gmail_agent = gmail_agent
        self.workdir = workdir
        self.max_tool_rounds = max(2, max_tool_rounds)

    def _memory_from_result(self, raw_text: str) -> dict[str, Any]:
        parsed = _extract_json_from_text(raw_text)
        if isinstance(parsed, dict):
            return parsed
        return {"raw": raw_text}

    def run(self, history: list[dict[str, Any]]) -> str:
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are the orchestration agent for three local agents: "
                    "1) Orchestrator (you), 2) Filesystem agent, 3) Gmail agent.\n"
                    "Rules:\n"
                    "- Use delegate_filesystem when file creation/read/write/list is needed.\n"
                    "- Use delegate_gmail when Gmail search/read/send is needed.\n"
                    "- For workflows requiring both, execute them in sequence and pass context.\n"
                    "- Never claim a file/email action happened without delegating.\n"
                    "- Never write placeholder files that pretend email content was retrieved when body is missing.\n"
                    "- Current working directory for files is: "
                    f"{self.workdir}\n"
                    "- Respond in the user's language.\n"
                    "- Final response must summarize executed steps and outcomes."
                ),
            }
        ]

        for msg in history:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role")
            content = msg.get("content")
            if role in {"user", "assistant"} and isinstance(content, str):
                messages.append({"role": role, "content": content})

        if len(messages) <= 1:
            raise ValueError("No conversation messages to process.")

        tools = orchestrator_tools_schema()
        last_fs_memory: dict[str, Any] = {}
        last_gmail_memory: dict[str, Any] = {}

        for _ in range(self.max_tool_rounds):
            raw = self.ollama_client.chat_once(messages=messages, tools=tools)
            assistant_msg = raw.get("message")
            if not isinstance(assistant_msg, dict):
                raise RuntimeError(f"Unexpected Ollama response: {raw}")

            content = assistant_msg.get("content")
            if not isinstance(content, str):
                content = ""
            tool_calls = assistant_msg.get("tool_calls")

            outbound: dict[str, Any] = {"role": "assistant", "content": content}
            if isinstance(tool_calls, list) and tool_calls:
                outbound["tool_calls"] = tool_calls
            messages.append(outbound)

            if not isinstance(tool_calls, list) or not tool_calls:
                return content.strip() or "No actions were executed."

            for call in tool_calls:
                if not isinstance(call, dict):
                    continue
                function = call.get("function")
                if not isinstance(function, dict):
                    continue
                name = function.get("name")
                if not isinstance(name, str) or not name:
                    continue
                arguments = _parse_tool_arguments(function.get("arguments", {}))
                task = arguments.get("task")
                if not isinstance(task, str) or not task.strip():
                    tool_result = "Tool error: Missing `task` string."
                    messages.append({"role": "tool", "tool_name": name, "content": tool_result})
                    continue

                if name == "delegate_filesystem":
                    augmented_task = task
                    selected_email = last_gmail_memory.get("selected_email")
                    if isinstance(selected_email, dict):
                        selected_message_id = str(selected_email.get("message_id", "")).strip()
                        email_body = str(selected_email.get("body", "")).strip()

                        # Deterministic recovery: if we have message_id but body is missing, force a direct read.
                        if selected_message_id and not email_body:
                            try:
                                refreshed = self.gmail_agent.read_email_direct(selected_message_id)
                                refreshed_email = refreshed.get("email")
                                if isinstance(refreshed_email, dict):
                                    selected_email = refreshed_email
                                    last_gmail_memory["selected_email"] = refreshed_email
                                    email_body = str(refreshed_email.get("body", "")).strip()
                            except Exception as exc:  # noqa: BLE001
                                tool_result = json.dumps(
                                    {
                                        "status": "error",
                                        "summary": (
                                            "Could not retrieve full email body before writing file. "
                                            f"message_id={selected_message_id}. error={exc}"
                                        ),
                                    },
                                    ensure_ascii=False,
                                )
                                messages.append(
                                    {
                                        "role": "tool",
                                        "tool_name": name,
                                        "content": _compact_tool_result_for_model(tool_result, max_chars=8000),
                                    }
                                )
                                continue

                        task_lower = task.lower()
                        writes_email_content = any(token in task_lower for token in ["email", "correo", "mail"])
                        if writes_email_content and not email_body:
                            tool_result = json.dumps(
                                {
                                    "status": "error",
                                    "summary": (
                                        "Skipping file write: the selected email has no recoverable body. "
                                        "Read a message with a non-empty body first."
                                    ),
                                },
                                ensure_ascii=False,
                            )
                            messages.append(
                                {
                                    "role": "tool",
                                    "tool_name": name,
                                    "content": _compact_tool_result_for_model(tool_result, max_chars=8000),
                                }
                            )
                            continue

                        augmented_task += (
                            "\n\nContext from Gmail (selected email):\n"
                            + json.dumps(selected_email, ensure_ascii=False)
                        )
                    tool_result = self.filesystem_agent.run(augmented_task)
                    last_fs_memory = self._memory_from_result(tool_result)
                elif name == "delegate_gmail":
                    augmented_task = task
                    written_files = last_fs_memory.get("written_files")
                    if isinstance(written_files, list) and written_files:
                        augmented_task += (
                            "\n\nContext from filesystem (written files):\n"
                            + json.dumps(written_files, ensure_ascii=False)
                        )
                    absolute_path = last_fs_memory.get("absolute_path")
                    if not isinstance(absolute_path, str):
                        paths = last_fs_memory.get("written_absolute_paths")
                        if isinstance(paths, list) and paths and isinstance(paths[0], str):
                            absolute_path = paths[0]
                    if isinstance(absolute_path, str) and absolute_path.strip():
                        augmented_task += (
                            "\n\nAbsolute path of the last generated file: "
                            + absolute_path.strip()
                        )
                    tool_result = self.gmail_agent.run(augmented_task)
                    last_gmail_memory = self._memory_from_result(tool_result)
                else:
                    tool_result = f"Tool error: Unknown orchestrator tool '{name}'."

                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": _compact_tool_result_for_model(tool_result, max_chars=8000),
                    }
                )

        raise RuntimeError("Orchestrator reached tool loop limit.")
