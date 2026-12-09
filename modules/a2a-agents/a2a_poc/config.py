from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class OllamaConfig:
    base_url: str
    model: str
    temperature: float = 0.2
    timeout_seconds: float = 60.0


@dataclass(slots=True)
class DelegationConfig:
    enabled: bool = True
    max_hops: int = 2


@dataclass(slots=True)
class AgentConfig:
    host: str
    port: int
    ollama: OllamaConfig
    peers: list[str]
    card: dict[str, Any]
    system_prompt: str
    delegation: DelegationConfig

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"


def load_agent_config(path: str | Path) -> AgentConfig:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    ollama_raw = raw["ollama"]
    delegation_raw = raw.get("delegation", {})

    return AgentConfig(
        host=raw["host"],
        port=int(raw["port"]),
        ollama=OllamaConfig(
            base_url=ollama_raw.get("base_url", "http://localhost:11434"),
            model=ollama_raw["model"],
            temperature=float(ollama_raw.get("temperature", 0.2)),
            timeout_seconds=float(ollama_raw.get("timeout_seconds", 60.0)),
        ),
        peers=list(raw.get("peers", [])),
        card=dict(raw["card"]),
        system_prompt=raw["system_prompt"],
        delegation=DelegationConfig(
            enabled=bool(delegation_raw.get("enabled", True)),
            max_hops=int(delegation_raw.get("max_hops", 2)),
        ),
    )

