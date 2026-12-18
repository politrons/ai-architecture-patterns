from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


def empty_state() -> dict[str, Any]:
    return {
        "metadata_cache": {},
        "log_offsets": {},
        "remote_log_cursors": {},
        "alert_history": {},
    }


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return empty_state()
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_state()
    state = empty_state()
    state.update(loaded if isinstance(loaded, dict) else {})
    return state


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=True, indent=2), encoding="utf-8")


def dedupe_alerts(
    alerts: list[dict[str, Any]],
    state: dict[str, Any],
    cooldown_seconds: int,
    max_alerts: int,
) -> tuple[list[dict[str, Any]], int]:
    now = time.time()
    history = state.setdefault("alert_history", {})
    emitted: list[dict[str, Any]] = []
    suppressed = 0

    for alert in alerts:
        fingerprint = str(alert.get("fingerprint") or alert.get("id") or "")
        if not fingerprint:
            emitted.append(alert)
            continue

        last_seen = float(history.get(fingerprint, 0))
        if now - last_seen < cooldown_seconds:
            suppressed += 1
            continue

        history[fingerprint] = now
        emitted.append(alert)
        if len(emitted) >= max_alerts:
            suppressed += len(alerts) - len(emitted) - suppressed
            break

    prune_before = now - max(cooldown_seconds * 12, 3600)
    state["alert_history"] = {
        key: value
        for key, value in history.items()
        if float(value) >= prune_before
    }
    return emitted, max(suppressed, 0)
