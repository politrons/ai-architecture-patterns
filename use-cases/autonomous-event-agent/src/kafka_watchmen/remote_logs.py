from __future__ import annotations

import base64
import json
import ssl
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import DetectionConfig, LogConfig, LokiConfig
from .detection import detect_log_line, make_alert


def _request(config: LokiConfig, start_ns: int, end_ns: int) -> Request:
    params = urlencode(
        {
            "query": config.query,
            "start": start_ns,
            "end": end_ns,
            "limit": config.limit,
            "direction": "forward",
        }
    )
    url = f"{config.base_url.rstrip('/')}/loki/api/v1/query_range?{params}"
    headers = {"Accept": "application/json"}

    if config.bearer_token:
        headers["Authorization"] = f"Bearer {config.bearer_token}"
    elif config.username or config.password:
        credentials = f"{config.username}:{config.password}".encode("utf-8")
        headers["Authorization"] = (
            "Basic " + base64.b64encode(credentials).decode("ascii")
        )
    if config.tenant_id:
        headers["X-Scope-OrgID"] = config.tenant_id

    return Request(url, headers=headers, method="GET")


def _ssl_context(config: LokiConfig) -> ssl.SSLContext | None:
    if not config.base_url.lower().startswith("https://"):
        return None
    if config.verify_tls:
        return ssl.create_default_context()

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def _query(config: LokiConfig, start_ns: int, end_ns: int) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"timeout": config.timeout_seconds}
    context = _ssl_context(config)
    if context is not None:
        kwargs["context"] = context

    with urlopen(_request(config, start_ns, end_ns), **kwargs) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if payload.get("status") != "success":
        raise RuntimeError(f"Loki query failed: {payload.get('status', 'unknown')}")
    return payload


def scan_loki(
    logs: LogConfig,
    detection: DetectionConfig,
    state: dict[str, Any],
) -> tuple[list[dict[str, Any]], int]:
    config = logs.loki
    if not config.enabled:
        return [], 0
    if not config.base_url:
        return [
            make_alert(
                source="loki",
                category="log-source-error",
                severity="critical",
                title="Loki log source is missing its base URL",
                detail="logs.loki.enabled is true but logs.loki.base_url is empty.",
                stable_parts=("loki", "missing-base-url"),
            )
        ], 0

    cursors = state.setdefault("remote_log_cursors", {})
    source_key = f"loki:{config.base_url}:{config.query}"
    now_ns = time.time_ns()
    previous_ns = int(cursors.get(source_key, 0) or 0)

    if previous_ns == 0 and logs.start_at_end:
        cursors[source_key] = now_ns
        return [], 0

    lookback_ns = config.lookback_seconds * 1_000_000_000
    overlap_ns = config.overlap_seconds * 1_000_000_000
    start_ns = max(previous_ns - overlap_ns, now_ns - lookback_ns)

    try:
        payload = _query(config, start_ns, now_ns)
    except Exception as exc:
        return [
            make_alert(
                source="loki",
                category="log-source-error",
                severity="critical",
                title="Loki log query failed",
                detail=str(exc),
                metadata={"base_url": config.base_url, "query": config.query},
                stable_parts=("loki", config.base_url, config.query, str(exc)),
            )
        ], 0

    alerts: list[dict[str, Any]] = []
    scanned_lines = 0
    streams = payload.get("data", {}).get("result", [])
    for stream in streams:
        labels = stream.get("stream", {})
        for timestamp, line in stream.get("values", []):
            scanned_lines += 1
            detected = detect_log_line(
                source_key,
                str(line),
                int(timestamp),
                detection,
            )
            if detected:
                detected["metadata"].update(
                    {"loki_labels": labels, "loki_timestamp_ns": str(timestamp)}
                )
                alerts.append(detected)

    cursors[source_key] = now_ns
    return alerts, scanned_lines
