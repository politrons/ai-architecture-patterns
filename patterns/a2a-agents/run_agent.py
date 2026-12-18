from __future__ import annotations

import argparse

import uvicorn

from a2a_poc.agent_runtime import AgentRuntime, create_app
from a2a_poc.config import load_agent_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one A2A + Ollama agent.")
    parser.add_argument("--config", required=True, help="Path to the agent config JSON.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_agent_config(args.config)
    runtime = AgentRuntime(config)
    app = create_app(runtime)

    uvicorn.run(app, host=config.host, port=config.port)


if __name__ == "__main__":
    main()

