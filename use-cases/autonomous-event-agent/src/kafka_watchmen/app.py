from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from fast_agent import FastAgent
from fast_agent.types import RequestParams

from .config import PROJECT_ROOT, load_config


FAST_AGENT_CONFIG = Path(
    os.environ.get("FAST_AGENT_CONFIG", PROJECT_ROOT / "fast-agent.yaml")
)

fast = FastAgent("Kafka Watchmen", config_path=str(FAST_AGENT_CONFIG))

DEFAULT_MODEL = "generic.orcarouter/Qwen3.8-27B-Uncensored:latest"

WATCHMAN_INSTRUCTION = """
You are Kafka Watchmen, an autonomous Kafka monitoring agent.

This is not a chat assistant. Each request is one scheduled monitoring tick.
Use the Kafka MCP and Mail MCP tools to perform the tick.

Required tick behavior:
1. Call Kafka MCP scan_once exactly once.
2. If scan_once returns one or more alerts, call Mail MCP send_alert_email once
   with the alerts list. The mail server owns SMTP delivery and may skip sends
   when email.enabled=false.
3. If scan_once returns no alerts, do not call the mail tool.
4. Return a concise operational summary with checked sources, alert count,
   suppressed alert count, and whether email was sent or skipped.

Detection policy:
- Treat Kafka consumer errors as incidents.
- Treat required topic metadata failures or missing required topics as incidents.
- Treat records in configured error topics, DLQ, DLT, or matching configured
  error-topic patterns as incidents.
- Treat JSON payloads with level/severity error/fatal/critical, explicit error
  fields, exception/stacktrace/traceback fields, or status/status_code >= 500 as
  incidents.
- Treat configured Kafka log keyword matches as incidents.

Do not invent Kafka state. Use only MCP tool results.
"""


def normalize_model_name(model: str) -> str:
    normalized = model.strip()
    return normalized if normalized.startswith("generic.") else f"generic.{normalized}"


def agent_model() -> str:
    configured = (os.environ.get("KAFKA_WATCHMEN_MODEL") or DEFAULT_MODEL).strip()
    return normalize_model_name(configured)


@fast.agent(
    name="watchman",
    instruction=WATCHMAN_INSTRUCTION,
    servers=["kafka", "mail"],
    tools={"kafka": ["scan_once"], "mail": ["send_alert_email"]},
    model=agent_model(),
    request_params=RequestParams(
        max_iterations=8,
        maxTokens=1200,
        temperature=0.1,
        use_history=False,
    ),
)
async def watchman() -> None:
    """Autonomous Kafka monitoring agent."""


def parse_runtime_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Kafka Watchmen as an autonomous FastAgent service.",
    )
    parser.add_argument("--once", action="store_true", help="run one scan tick and exit")
    parser.add_argument(
        "--interval-seconds",
        type=float,
        default=None,
        help="override runtime.interval_seconds from config",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=None,
        help="stop after N scan ticks",
    )
    parser.add_argument(
        "--watchmen-config",
        default=None,
        help="path to config/watchmen.yaml",
    )
    args, remaining = parser.parse_known_args(argv)
    sys.argv = [sys.argv[0], *remaining]
    return args


def tick_prompt(iteration: int) -> str:
    timestamp = datetime.now(UTC).isoformat()
    return (
        f"Autonomous Kafka Watchmen tick #{iteration} at {timestamp}. "
        "Run the required tick behavior now."
    )


async def run_loop(args: argparse.Namespace) -> None:
    if args.watchmen_config:
        os.environ["KAFKA_WATCHMEN_CONFIG"] = args.watchmen_config

    config = load_config(os.environ.get("KAFKA_WATCHMEN_CONFIG"))
    interval = args.interval_seconds or config.runtime.interval_seconds
    max_iterations = 1 if args.once else args.max_iterations

    async with fast.run() as agent:
        iteration = 0
        while True:
            iteration += 1
            result = await agent.watchman.send(tick_prompt(iteration))
            print(result, flush=True)

            if max_iterations is not None and iteration >= max_iterations:
                break

            await asyncio.sleep(interval)


async def main() -> None:
    args = parse_runtime_args(sys.argv[1:])
    await run_loop(args)


def cli() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    cli()
