"""Register the agents and manage one FastAgent session."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from inspect import signature
from pathlib import Path

from fast_agent import FastAgent
from fast_agent.agents.tool_runner import ToolRunnerHooks
from fast_agent.core.agent_app import AgentApp
from fast_agent.types import RequestParams

from filesystem_agent import register_filesystem_agent
from gmail_agent import check_mailbox, register_gmail_agent
from orchestrator_agent import register_orchestrator_agent

CONFIG_PATH = Path(__file__).resolve().parents[1] / "fast-agent.yaml"


def declare_agents(config_path: Path = CONFIG_PATH) -> FastAgent:
    # FastAgent 0.7 in the shared environment uses the older isolation flag.
    legacy = "isolated" not in signature(FastAgent).parameters
    fast = FastAgent(
        "Local Multi-Agent Orchestrator",
        config_path=str(config_path),
        parse_cli_args=False,
        **({"noenv": True} if legacy else {"isolated": True}),
    )
    config = fast.config["orchestrator"]
    account = config.get("gmail_account")
    if not isinstance(account, str) or not account.strip():
        raise ValueError("Set orchestrator.gmail_account in fast-agent.yaml.")
    model = fast.config["default_model"]
    if legacy and model.startswith("codexresponses."):
        raise RuntimeError(
            "Run Codex with uv run --isolated --python ../../.venv/bin/python "
            "--with-requirements requirements.txt python src/multi_agent_server.py"
        )
    root = Path(fast.config["mcp"]["servers"]["filesystem"]["cwd"]).resolve()
    root.mkdir(parents=True, exist_ok=True)

    params = RequestParams(
        **config["request_params"],
        **(config["ollama"] if model.startswith("generic.") else {}),
        streaming_timeout=config["timeout"],
        use_history=True,
    )
    common = {
        "use_history": True,
        "request_params": params,
        "skills": [],
        "resources": {},
        "prompts": {},
    }
    register_filesystem_agent(fast, root, common)
    register_gmail_agent(fast, account, **common)
    register_orchestrator_agent(fast, config["timeout"], common)
    return fast


@asynccontextmanager
async def agent_session(fast: FastAgent) -> AsyncIterator[AgentApp]:
    """Yield the running agents and close their MCP connections on exit."""
    config = fast.config["orchestrator"]
    async with AsyncExitStack() as stack:
        async with asyncio.timeout(config["startup_timeout"]):
            # enter_async_context starts FastAgent and returns its AgentApp.
            # Only startup is timed. The outer stack keeps the session open
            # across yield and runs FastAgent's MCP cleanup when the stack exits.
            agents = await stack.enter_async_context(fast.run())
        agents.gmail.tool_runner_hooks = ToolRunnerHooks(before_tool_call=check_mailbox)
        yield agents
