from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "watchmen.yaml"
EXAMPLE_CONFIG_PATH = PROJECT_ROOT / "config" / "watchmen.example.yaml"

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    pass
else:
    load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_ERROR_KEYWORDS = (
    "ERROR",
    "FATAL",
    "Exception",
    "Traceback",
    "SerializationException",
    "DeserializationException",
    "TimeoutException",
    "SaslAuthenticationException",
    "AuthorizationException",
    "GroupAuthorizationException",
    "TopicAuthorizationException",
    "OffsetOutOfRangeException",
    "CommitFailedException",
    "RecordTooLargeException",
    "CorruptRecordException",
    "InvalidReplicationFactorException",
    "INVALID_REPLICATION_FACTOR",
    "UnknownTopicOrPartition",
    "LeaderNotAvailable",
    "NotLeaderForPartition",
    "OutOfMemoryError",
    "connection refused",
)
DEFAULT_CRITICAL_KEYWORDS = (
    "FATAL",
    "OutOfMemoryError",
    "SaslAuthenticationException",
    "AuthorizationException",
)
DEFAULT_DEAD_LETTER_PATTERNS = ("*.DLQ", "*.DLT", "*.error", "*-error", "*_error")
DEFAULT_JSON_ERROR_FIELDS = (
    "level",
    "severity",
    "error",
    "exception",
    "stacktrace",
    "traceback",
    "status",
    "status_code",
)

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::([^}]*))?\}")


def expand_env(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_PATTERN.sub(
            lambda match: os.environ.get(match.group(1), match.group(2) or ""),
            value,
        )
    if isinstance(value, list):
        return [expand_env(item) for item in value]
    if isinstance(value, dict):
        return {key: expand_env(item) for key, item in value.items()}
    return value


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise RuntimeError("PyYAML is required to read watchmen YAML config.") from exc

    with path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"config root must be a mapping: {path}")
    return expand_env(raw)


def _mapping(value: Any, name: str) -> Mapping[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a mapping")
    return value


def _string_list(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return tuple(item.strip() for item in value.split(",") if item.strip())
    if isinstance(value, list | tuple):
        return tuple(str(item).strip() for item in value if str(item).strip())
    raise ValueError(f"expected string or list, got {type(value).__name__}")


def _int(value: Any, default: int) -> int:
    if value in (None, ""):
        return default
    return int(value)


def _float(value: Any, default: float) -> float:
    if value in (None, ""):
        return default
    return float(value)


def _bool(value: Any, default: bool) -> bool:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _dict(value: Any, name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a mapping")
    return dict(value)


@dataclass(frozen=True)
class RuntimeConfig:
    interval_seconds: float = 30.0


@dataclass(frozen=True)
class KafkaConfig:
    bootstrap_servers: str = "localhost:9092"
    client_id: str = "kafka-watchmen"
    group_id: str = "kafka-watchmen"
    start_from: str = "latest"
    commit_offsets: bool = False
    poll_timeout_seconds: float = 1.0
    scan_timeout_seconds: float = 10.0
    max_messages_per_scan: int = 200
    metadata_cache_ttl_seconds: int = 60
    admin_timeout_seconds: int = 10
    topics: tuple[str, ...] = ()
    error_topics: tuple[str, ...] = ()
    required_topics: tuple[str, ...] = ()
    client_config: dict[str, Any] = field(default_factory=dict)
    consumer_config: dict[str, Any] = field(default_factory=dict)

    def all_consumer_topics(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.topics, *self.error_topics)))

    def base_client_config(self) -> dict[str, Any]:
        config = dict(self.client_config)
        config["bootstrap.servers"] = self.bootstrap_servers
        config["client.id"] = self.client_id
        return config

    def consumer_client_config(self) -> dict[str, Any]:
        config = self.base_client_config()
        config.update(self.consumer_config)
        config["group.id"] = self.group_id
        config["auto.offset.reset"] = self.start_from
        config["enable.auto.commit"] = False
        config["enable.partition.eof"] = True
        return config


@dataclass(frozen=True)
class LokiConfig:
    enabled: bool = False
    base_url: str = ""
    query: str = '{job="kafka"}'
    lookback_seconds: int = 300
    overlap_seconds: int = 5
    timeout_seconds: int = 15
    limit: int = 1000
    username: str = ""
    password: str = ""
    bearer_token: str = ""
    tenant_id: str = ""
    verify_tls: bool = True


@dataclass(frozen=True)
class LogConfig:
    paths: tuple[str, ...] = ()
    start_at_end: bool = True
    alert_on_missing_paths: bool = False
    max_lines_per_file: int = 1000
    max_bytes_per_scan: int = 1_048_576
    loki: LokiConfig = field(default_factory=LokiConfig)


@dataclass(frozen=True)
class DetectionConfig:
    max_payload_chars: int = 4096
    min_error_status_code: int = 500
    dead_letter_topic_patterns: tuple[str, ...] = DEFAULT_DEAD_LETTER_PATTERNS
    json_error_fields: tuple[str, ...] = DEFAULT_JSON_ERROR_FIELDS
    error_keywords: tuple[str, ...] = DEFAULT_ERROR_KEYWORDS
    critical_keywords: tuple[str, ...] = DEFAULT_CRITICAL_KEYWORDS


@dataclass(frozen=True)
class AlertingConfig:
    max_alerts_per_scan: int = 25
    cooldown_seconds: int = 300


@dataclass(frozen=True)
class EmailConfig:
    enabled: bool = False
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    use_tls: bool = False
    use_ssl: bool = False
    timeout_seconds: int = 15
    username: str = ""
    password: str = ""
    from_address: str = "kafka-watchmen@example.local"
    to_addresses: tuple[str, ...] = ("ops@example.local",)


@dataclass(frozen=True)
class StateConfig:
    path: str = "data/watchmen-state.json"


@dataclass(frozen=True)
class WatchmenConfig:
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)
    kafka: KafkaConfig = field(default_factory=KafkaConfig)
    logs: LogConfig = field(default_factory=LogConfig)
    detection: DetectionConfig = field(default_factory=DetectionConfig)
    alerting: AlertingConfig = field(default_factory=AlertingConfig)
    email: EmailConfig = field(default_factory=EmailConfig)
    state: StateConfig = field(default_factory=StateConfig)
    root: Path = PROJECT_ROOT

    @classmethod
    def from_mapping(
        cls,
        data: Mapping[str, Any],
        root: Path | None = None,
    ) -> WatchmenConfig:
        runtime_raw = _mapping(data.get("runtime"), "runtime")
        kafka_raw = _mapping(data.get("kafka"), "kafka")
        logs_raw = _mapping(data.get("logs"), "logs")
        loki_raw = _mapping(logs_raw.get("loki"), "logs.loki")
        detection_raw = _mapping(data.get("detection"), "detection")
        alerting_raw = _mapping(data.get("alerting"), "alerting")
        email_raw = _mapping(data.get("email"), "email")
        state_raw = _mapping(data.get("state"), "state")

        to_addresses = _string_list(
            email_raw.get("to_addresses", email_raw.get("to_address"))
        ) or ("ops@example.local",)

        return cls(
            runtime=RuntimeConfig(
                interval_seconds=_float(runtime_raw.get("interval_seconds"), 30.0),
            ),
            kafka=KafkaConfig(
                bootstrap_servers=str(
                    kafka_raw.get("bootstrap_servers", "localhost:9092")
                ),
                client_id=str(kafka_raw.get("client_id", "kafka-watchmen")),
                group_id=str(kafka_raw.get("group_id", "kafka-watchmen")),
                start_from=str(kafka_raw.get("start_from", "latest")),
                commit_offsets=_bool(kafka_raw.get("commit_offsets"), False),
                poll_timeout_seconds=_float(
                    kafka_raw.get("poll_timeout_seconds"), 1.0
                ),
                scan_timeout_seconds=_float(
                    kafka_raw.get("scan_timeout_seconds"), 10.0
                ),
                max_messages_per_scan=_int(
                    kafka_raw.get("max_messages_per_scan"), 200
                ),
                metadata_cache_ttl_seconds=_int(
                    kafka_raw.get("metadata_cache_ttl_seconds"), 60
                ),
                admin_timeout_seconds=_int(kafka_raw.get("admin_timeout_seconds"), 10),
                topics=_string_list(kafka_raw.get("topics")),
                error_topics=_string_list(kafka_raw.get("error_topics")),
                required_topics=_string_list(kafka_raw.get("required_topics")),
                client_config=_dict(kafka_raw.get("client_config"), "kafka.client_config"),
                consumer_config=_dict(
                    kafka_raw.get("consumer_config"), "kafka.consumer_config"
                ),
            ),
            logs=LogConfig(
                paths=_string_list(logs_raw.get("paths")),
                start_at_end=_bool(logs_raw.get("start_at_end"), True),
                alert_on_missing_paths=_bool(
                    logs_raw.get("alert_on_missing_paths"), False
                ),
                max_lines_per_file=_int(logs_raw.get("max_lines_per_file"), 1000),
                max_bytes_per_scan=_int(logs_raw.get("max_bytes_per_scan"), 1_048_576),
                loki=LokiConfig(
                    enabled=_bool(loki_raw.get("enabled"), False),
                    base_url=str(loki_raw.get("base_url", "")),
                    query=str(loki_raw.get("query", '{job="kafka"}')),
                    lookback_seconds=_int(loki_raw.get("lookback_seconds"), 300),
                    overlap_seconds=_int(loki_raw.get("overlap_seconds"), 5),
                    timeout_seconds=_int(loki_raw.get("timeout_seconds"), 15),
                    limit=_int(loki_raw.get("limit"), 1000),
                    username=str(loki_raw.get("username", "")),
                    password=str(loki_raw.get("password", "")),
                    bearer_token=str(loki_raw.get("bearer_token", "")),
                    tenant_id=str(loki_raw.get("tenant_id", "")),
                    verify_tls=_bool(loki_raw.get("verify_tls"), True),
                ),
            ),
            detection=DetectionConfig(
                max_payload_chars=_int(detection_raw.get("max_payload_chars"), 4096),
                min_error_status_code=_int(
                    detection_raw.get("min_error_status_code"), 500
                ),
                dead_letter_topic_patterns=_string_list(
                    detection_raw.get("dead_letter_topic_patterns")
                )
                or DEFAULT_DEAD_LETTER_PATTERNS,
                json_error_fields=_string_list(detection_raw.get("json_error_fields"))
                or DEFAULT_JSON_ERROR_FIELDS,
                error_keywords=_string_list(detection_raw.get("error_keywords"))
                or DEFAULT_ERROR_KEYWORDS,
                critical_keywords=_string_list(detection_raw.get("critical_keywords"))
                or DEFAULT_CRITICAL_KEYWORDS,
            ),
            alerting=AlertingConfig(
                max_alerts_per_scan=_int(alerting_raw.get("max_alerts_per_scan"), 25),
                cooldown_seconds=_int(alerting_raw.get("cooldown_seconds"), 300),
            ),
            email=EmailConfig(
                enabled=_bool(email_raw.get("enabled"), False),
                smtp_host=str(email_raw.get("smtp_host", "localhost")),
                smtp_port=_int(email_raw.get("smtp_port"), 1025),
                use_tls=_bool(email_raw.get("use_tls"), False),
                use_ssl=_bool(email_raw.get("use_ssl"), False),
                timeout_seconds=_int(email_raw.get("timeout_seconds"), 15),
                username=str(email_raw.get("username", "")),
                password=str(email_raw.get("password", "")),
                from_address=str(
                    email_raw.get("from_address", "kafka-watchmen@example.local")
                ),
                to_addresses=to_addresses,
            ),
            state=StateConfig(path=str(state_raw.get("path", "data/watchmen-state.json"))),
            root=root or PROJECT_ROOT,
        )

    def resolve_path(self, path: str) -> Path:
        candidate = Path(path).expanduser()
        return candidate if candidate.is_absolute() else (self.root / candidate)

    def state_file(self) -> Path:
        return self.resolve_path(self.state.path)

    def sanitized(self) -> dict[str, Any]:
        return {
            "runtime": {"interval_seconds": self.runtime.interval_seconds},
            "kafka": {
                "bootstrap_servers": self.kafka.bootstrap_servers,
                "client_id": self.kafka.client_id,
                "group_id": self.kafka.group_id,
                "start_from": self.kafka.start_from,
                "commit_offsets": self.kafka.commit_offsets,
                "topics": list(self.kafka.topics),
                "error_topics": list(self.kafka.error_topics),
                "required_topics": list(self.kafka.required_topics),
            },
            "logs": {
                "paths": list(self.logs.paths),
                "start_at_end": self.logs.start_at_end,
                "alert_on_missing_paths": self.logs.alert_on_missing_paths,
                "loki": {
                    "enabled": self.logs.loki.enabled,
                    "base_url": self.logs.loki.base_url,
                    "query": self.logs.loki.query,
                    "lookback_seconds": self.logs.loki.lookback_seconds,
                    "overlap_seconds": self.logs.loki.overlap_seconds,
                    "verify_tls": self.logs.loki.verify_tls,
                    "username": bool(self.logs.loki.username),
                    "password": bool(self.logs.loki.password),
                    "bearer_token": bool(self.logs.loki.bearer_token),
                    "tenant_id": bool(self.logs.loki.tenant_id),
                },
            },
            "email": {
                "enabled": self.email.enabled,
                "smtp_host": self.email.smtp_host,
                "smtp_port": self.email.smtp_port,
                "use_tls": self.email.use_tls,
                "use_ssl": self.email.use_ssl,
                "from_address": self.email.from_address,
                "to_addresses": list(self.email.to_addresses),
                "username": bool(self.email.username),
                "password": bool(self.email.password),
            },
            "state": {"path": str(self.state_file())},
        }


def config_path(path: str | None = None) -> Path:
    configured = path or os.environ.get("KAFKA_WATCHMEN_CONFIG")
    if configured:
        selected = Path(configured).expanduser()
        if not selected.is_absolute():
            selected = PROJECT_ROOT / selected
        return selected.resolve()
    return DEFAULT_CONFIG_PATH


def load_config(path: str | None = None) -> WatchmenConfig:
    selected = config_path(path)
    if not selected.exists() and selected == DEFAULT_CONFIG_PATH:
        selected = EXAMPLE_CONFIG_PATH
    raw = _read_yaml(selected)
    return WatchmenConfig.from_mapping(raw, root=PROJECT_ROOT)
