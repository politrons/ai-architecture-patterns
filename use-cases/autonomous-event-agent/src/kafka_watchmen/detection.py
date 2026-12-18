from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from fnmatch import fnmatch
from typing import Any, Iterable

from .config import DetectionConfig


JSON_ERROR_LEVELS = {"error", "fatal", "critical", "panic"}


@dataclass(frozen=True)
class DetectedError:
    id: str
    fingerprint: str
    source: str
    category: str
    severity: str
    title: str
    detail: str
    observed_at: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def fingerprint(parts: Iterable[Any]) -> str:
    material = "|".join(str(part) for part in parts)
    return hashlib.sha256(material.encode("utf-8", errors="replace")).hexdigest()[:24]


def clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 15)] + "...<truncated>"


def decode_value(value: Any, limit: int) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return clip(value.decode("utf-8", errors="replace"), limit)
    return clip(str(value), limit)


def keyword_match(text: str, keywords: Iterable[str]) -> str | None:
    lower = text.lower()
    for keyword in keywords:
        if keyword and keyword.lower() in lower:
            return keyword
    return None


def severity_for_text(text: str, config: DetectionConfig) -> str:
    return "critical" if keyword_match(text, config.critical_keywords) else "error"


def make_alert(
    *,
    source: str,
    category: str,
    severity: str,
    title: str,
    detail: str,
    metadata: dict[str, Any] | None = None,
    stable_parts: Iterable[Any] | None = None,
) -> dict[str, Any]:
    parts = list(stable_parts or (source, category, title, detail))
    alert_fingerprint = fingerprint(parts)
    return DetectedError(
        id=alert_fingerprint,
        fingerprint=alert_fingerprint,
        source=source,
        category=category,
        severity=severity,
        title=title,
        detail=detail,
        observed_at=utc_now(),
        metadata=metadata or {},
    ).to_dict()


def topic_is_error_channel(
    topic: str,
    error_topics: Iterable[str],
    patterns: Iterable[str],
) -> bool:
    if topic in set(error_topics):
        return True
    return any(fnmatch(topic, pattern) for pattern in patterns)


def _call(obj: Any, method_name: str, default: Any = None) -> Any:
    method = getattr(obj, method_name, None)
    if not callable(method):
        return default
    try:
        return method()
    except Exception:
        return default


def _parse_json(text: str) -> Any:
    stripped = text.strip()
    if not stripped or stripped[0] not in "[{":
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


def _flatten_json(value: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(value, dict):
        items: dict[str, Any] = {}
        for key, nested in value.items():
            full_key = f"{prefix}.{key}" if prefix else str(key)
            items.update(_flatten_json(nested, full_key))
        return items
    if isinstance(value, list):
        return {prefix: value}
    return {prefix: value}


def _truthy_error_value(value: Any) -> bool:
    if value in (None, "", False, 0):
        return False
    if isinstance(value, str):
        return value.strip().lower() not in {"false", "0", "none", "null", "ok"}
    return True


def _json_reasons(
    parsed: Any,
    config: DetectionConfig,
) -> tuple[list[str], str]:
    if parsed is None:
        return [], "error"

    flattened = _flatten_json(parsed)
    wanted = {field.lower() for field in config.json_error_fields}
    reasons: list[str] = []
    severity = "error"

    for key, value in flattened.items():
        simple_key = key.rsplit(".", 1)[-1].lower()
        if simple_key not in wanted:
            continue

        if simple_key in {"level", "severity"}:
            level = str(value).strip().lower()
            if level in JSON_ERROR_LEVELS:
                reasons.append(f"json field {key}={value}")
                severity = "critical" if level in {"fatal", "critical", "panic"} else severity
            continue

        if simple_key in {"status", "status_code"}:
            try:
                status_code = int(value)
            except (TypeError, ValueError):
                continue
            if status_code >= config.min_error_status_code:
                reasons.append(f"json field {key}={status_code}")
            continue

        if _truthy_error_value(value):
            reasons.append(f"json field {key} is present")

    return reasons, severity


def detect_message_error(
    message: Any,
    config: DetectionConfig,
    error_topics: Iterable[str] = (),
) -> dict[str, Any] | None:
    topic = str(_call(message, "topic", ""))
    partition = _call(message, "partition", None)
    offset = _call(message, "offset", None)
    key = decode_value(_call(message, "key", None), 512)
    payload = decode_value(_call(message, "value", None), config.max_payload_chars)

    reasons: list[str] = []
    severity = "error"

    if topic_is_error_channel(topic, error_topics, config.dead_letter_topic_patterns):
        reasons.append(f"message consumed from error topic {topic}")

    parsed = _parse_json(payload)
    json_reasons, json_severity = _json_reasons(parsed, config)
    reasons.extend(json_reasons)
    if json_severity == "critical":
        severity = "critical"

    matched_keyword = keyword_match(payload, config.error_keywords)
    if matched_keyword:
        reasons.append(f"payload matched keyword {matched_keyword}")
        severity = severity_for_text(payload, config)

    if not reasons:
        return None

    title = reasons[0]
    detail = "; ".join(dict.fromkeys(reasons))
    metadata = {
        "topic": topic,
        "partition": partition,
        "offset": offset,
        "key": key,
        "payload_excerpt": payload,
    }
    return make_alert(
        source="kafka-topic",
        category="message-error",
        severity=severity,
        title=title,
        detail=detail,
        metadata=metadata,
        stable_parts=("message", topic, partition, offset, detail),
    )


def detect_log_line(
    path: str,
    line: str,
    line_number: int | None,
    config: DetectionConfig,
) -> dict[str, Any] | None:
    matched_keyword = keyword_match(line, config.error_keywords)
    if not matched_keyword:
        return None

    severity = severity_for_text(line, config)
    title = f"Kafka log matched keyword {matched_keyword}"
    metadata = {
        "path": path,
        "line_number": line_number,
        "line_excerpt": clip(line.strip(), config.max_payload_chars),
        "matched_keyword": matched_keyword,
    }
    return make_alert(
        source="kafka-log",
        category="log-error",
        severity=severity,
        title=title,
        detail=line.strip(),
        metadata=metadata,
        stable_parts=("log", path, line_number, line.strip()),
    )
