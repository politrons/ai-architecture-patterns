from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

from .config import WatchmenConfig, load_config
from .detection import detect_log_line, detect_message_error, make_alert, utc_now
from .remote_logs import scan_loki
from .state import dedupe_alerts, load_state, save_state


mcp = FastMCP(
    "Kafka Watchmen Kafka",
    instructions=(
        "Scan configured Kafka topics, Kafka error topics, broker metadata, "
        "and Kafka log files. Return structured alerts only."
    ),
)

_consumer: Any | None = None
_consumer_topics: tuple[str, ...] = ()


@mcp.tool()
def scan_once(config_path: str | None = None) -> dict[str, Any]:
    """Run one complete Kafka Watchmen scan and persist caches/offsets."""
    config = load_config(config_path)
    state = load_state(config.state_file())
    raw_alerts: list[dict[str, Any]] = []
    checked = {
        "metadata": False,
        "topics": list(config.kafka.all_consumer_topics()),
        "logs": [
            *config.logs.paths,
            *([f"loki:{config.logs.loki.base_url}"] if config.logs.loki.enabled else []),
        ],
        "messages_consumed": 0,
        "log_lines_scanned": 0,
    }

    try:
        if _metadata_is_stale(config, state):
            raw_alerts.extend(_cache_metadata(config, state))
            checked["metadata"] = True

        topic_alerts, consumed = _poll_topics(config)
        raw_alerts.extend(topic_alerts)
        checked["messages_consumed"] = consumed

        log_alerts, scanned_lines = _scan_logs(config, state)
        raw_alerts.extend(log_alerts)
        checked["log_lines_scanned"] = scanned_lines
    except Exception as exc:
        raw_alerts.append(
            make_alert(
                source="kafka-watchmen",
                category="scan-error",
                severity="critical",
                title="Kafka Watchmen scan failed",
                detail=str(exc),
                stable_parts=("scan", str(exc)),
            )
        )

    alerts, suppressed = dedupe_alerts(
        raw_alerts,
        state,
        cooldown_seconds=config.alerting.cooldown_seconds,
        max_alerts=config.alerting.max_alerts_per_scan,
    )
    save_state(config.state_file(), state)

    return {
        "ok": not alerts,
        "observed_at": utc_now(),
        "alerts": alerts,
        "raw_alert_count": len(raw_alerts),
        "suppressed_alert_count": suppressed,
        "checked": checked,
        "metadata_cache": state.get("metadata_cache", {}),
        "state_path": str(config.state_file()),
    }


def close_consumer() -> dict[str, Any]:
    """Close the cached Kafka consumer for direct Python callers."""
    _close_consumer()
    return {"ok": True}


def main() -> None:
    """Run the Kafka MCP server over stdio."""
    mcp.run(transport="stdio", show_banner=False)


def _confluent() -> tuple[Any, Any, Any]:
    try:
        from confluent_kafka import Consumer, KafkaError
        from confluent_kafka.admin import AdminClient
    except ImportError as exc:
        raise RuntimeError("Install confluent-kafka to scan Kafka.") from exc
    return Consumer, KafkaError, AdminClient


def _close_consumer() -> None:
    global _consumer, _consumer_topics
    if _consumer is not None:
        try:
            _consumer.close()
        finally:
            _consumer = None
            _consumer_topics = ()


def _get_consumer(config: WatchmenConfig, topics: tuple[str, ...]) -> Any:
    global _consumer, _consumer_topics
    Consumer, _, _ = _confluent()
    if _consumer is not None and _consumer_topics == topics:
        return _consumer

    _close_consumer()
    _consumer = Consumer(config.kafka.consumer_client_config())
    _consumer.subscribe(list(topics))
    _consumer_topics = topics
    return _consumer


def _metadata_is_stale(config: WatchmenConfig, state: dict[str, Any]) -> bool:
    cache = state.get("metadata_cache") or {}
    updated_at = float(cache.get("updated_at_epoch", 0) or 0)
    return time.time() - updated_at >= config.kafka.metadata_cache_ttl_seconds


def _cache_metadata(config: WatchmenConfig, state: dict[str, Any]) -> list[dict[str, Any]]:
    _, _, AdminClient = _confluent()
    admin = AdminClient(config.kafka.base_client_config())
    alerts: list[dict[str, Any]] = []

    try:
        metadata = admin.list_topics(timeout=config.kafka.admin_timeout_seconds)
    except Exception as exc:
        alerts.append(
            make_alert(
                source="kafka-admin",
                category="metadata-error",
                severity="critical",
                title="Kafka metadata request failed",
                detail=str(exc),
                metadata={"bootstrap_servers": config.kafka.bootstrap_servers},
                stable_parts=("metadata", config.kafka.bootstrap_servers, str(exc)),
            )
        )
        return alerts

    brokers = [
        {"id": broker_id, "host": broker.host, "port": broker.port}
        for broker_id, broker in sorted(metadata.brokers.items())
    ]
    topics = sorted(metadata.topics.keys())
    topic_errors = {
        name: str(topic.error)
        for name, topic in metadata.topics.items()
        if getattr(topic, "error", None)
    }

    state["metadata_cache"] = {
        "updated_at": utc_now(),
        "updated_at_epoch": time.time(),
        "cluster_id": getattr(metadata, "cluster_id", None),
        "controller_id": getattr(metadata, "controller_id", None),
        "brokers": brokers,
        "topics": topics,
        "topic_errors": topic_errors,
    }

    if not brokers:
        alerts.append(
            make_alert(
                source="kafka-admin",
                category="metadata-error",
                severity="critical",
                title="Kafka metadata returned no brokers",
                detail=f"No brokers returned by {config.kafka.bootstrap_servers}",
                stable_parts=("metadata", "no-brokers", config.kafka.bootstrap_servers),
            )
        )

    missing_topics = sorted(set(config.kafka.required_topics) - set(topics))
    for topic in missing_topics:
        alerts.append(
            make_alert(
                source="kafka-admin",
                category="topic-missing",
                severity="critical",
                title=f"Required Kafka topic is missing: {topic}",
                detail=f"Configured topic {topic} was not found in cluster metadata.",
                metadata={"topic": topic},
                stable_parts=("metadata", "missing-topic", topic),
            )
        )

    for topic, error in topic_errors.items():
        alerts.append(
            make_alert(
                source="kafka-admin",
                category="topic-error",
                severity="error",
                title=f"Kafka metadata reports topic error: {topic}",
                detail=error,
                metadata={"topic": topic},
                stable_parts=("metadata", "topic-error", topic, error),
            )
        )

    return alerts


def _consumer_error_alert(config: WatchmenConfig, error: Any) -> dict[str, Any]:
    text = str(error)
    fatal = bool(getattr(error, "fatal", lambda: False)())
    return make_alert(
        source="kafka-consumer",
        category="consumer-error",
        severity="critical" if fatal else "error",
        title="Kafka consumer returned an error",
        detail=text,
        metadata={"bootstrap_servers": config.kafka.bootstrap_servers},
        stable_parts=("consumer", config.kafka.bootstrap_servers, text),
    )


def _poll_topics(config: WatchmenConfig) -> tuple[list[dict[str, Any]], int]:
    topics = config.kafka.all_consumer_topics()
    if not topics:
        return [], 0

    _, KafkaError, _ = _confluent()
    consumer = _get_consumer(config, topics)
    alerts: list[dict[str, Any]] = []
    consumed = 0
    deadline = time.monotonic() + config.kafka.scan_timeout_seconds

    while consumed < config.kafka.max_messages_per_scan and time.monotonic() < deadline:
        message = consumer.poll(config.kafka.poll_timeout_seconds)
        if message is None:
            continue

        error = message.error()
        if error is not None:
            code = error.code() if hasattr(error, "code") else None
            if code == KafkaError._PARTITION_EOF:
                continue
            alerts.append(_consumer_error_alert(config, error))
            continue

        consumed += 1
        detected = detect_message_error(
            message,
            config.detection,
            error_topics=config.kafka.error_topics,
        )
        if detected:
            alerts.append(detected)

        if config.kafka.commit_offsets:
            consumer.commit(message=message, asynchronous=False)

    return alerts, consumed


def _scan_log_file(
    config: WatchmenConfig,
    state: dict[str, Any],
    path: Path,
) -> tuple[list[dict[str, Any]], int]:
    offsets = state.setdefault("log_offsets", {})
    key = str(path)
    alerts: list[dict[str, Any]] = []

    if not path.exists():
        if config.logs.alert_on_missing_paths:
            alerts.append(
                make_alert(
                    source="kafka-log",
                    category="log-missing",
                    severity="error",
                    title=f"Configured Kafka log file is missing: {path}",
                    detail=f"Configured log path does not exist: {path}",
                    metadata={"path": str(path)},
                    stable_parts=("log", "missing", path),
                )
            )
        return alerts, 0

    stat = path.stat()
    previous = offsets.get(key) or {}
    previous_inode = previous.get("inode")
    previous_position = int(previous.get("position", 0) or 0)
    inode_changed = previous_inode is not None and previous_inode != stat.st_ino
    position = previous_position

    if key not in offsets and config.logs.start_at_end:
        offsets[key] = {"inode": stat.st_ino, "position": stat.st_size}
        return [], 0
    if inode_changed or position > stat.st_size:
        position = 0

    start = max(position, stat.st_size - config.logs.max_bytes_per_scan)
    with path.open("rb") as file:
        file.seek(start)
        chunk = file.read(config.logs.max_bytes_per_scan)
        end_position = file.tell()

    text = chunk.decode("utf-8", errors="replace")
    lines = text.splitlines()[-config.logs.max_lines_per_file :]
    base_line = int(previous.get("line_number", 0) or 0)

    for index, line in enumerate(lines, start=1):
        detected = detect_log_line(str(path), line, base_line + index, config.detection)
        if detected:
            alerts.append(detected)

    offsets[key] = {
        "inode": stat.st_ino,
        "position": end_position,
        "line_number": base_line + len(lines),
    }
    return alerts, len(lines)


def _scan_logs(config: WatchmenConfig, state: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    alerts: list[dict[str, Any]] = []
    scanned_lines = 0
    for configured_path in config.logs.paths:
        path = config.resolve_path(configured_path)
        file_alerts, line_count = _scan_log_file(config, state, path)
        alerts.extend(file_alerts)
        scanned_lines += line_count
    loki_alerts, loki_lines = scan_loki(config.logs, config.detection, state)
    alerts.extend(loki_alerts)
    scanned_lines += loki_lines
    return alerts, scanned_lines


if __name__ == "__main__":
    main()
