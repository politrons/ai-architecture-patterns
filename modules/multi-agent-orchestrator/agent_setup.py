"""Configure FastAgent, register the individual agents, and manage its session."""

import asyncio
import shlex
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from fast_agent import FastAgent
from fast_agent.agents.tool_runner import ToolRunnerHooks
from fast_agent.types import RequestParams

from agent_policy import GmailPolicy
from filesystem_agent import register_filesystem_agent
from gmail_agent import register_gmail_agent
from orchestrator_agent import register_orchestrator_agent

CONFIG_PATH = Path(__file__).with_name("fast-agent.yaml")


def configured_yaml(args) -> dict:
    """Overlay existing CLI settings without changing process environment or the source YAML."""
    config = yaml.safe_load(CONFIG_PATH.read_text())
    config["default_model"] = f"generic.{args.model}"
    config["generic"]["base_url"] = args.ollama.rstrip("/") + "/v1"
    servers = config["mcp"]["servers"]
    servers["filesystem"]["args"][-1] = str(Path(args.workdir).resolve())
    servers["filesystem"]["cwd"] = str(Path(args.workdir).resolve())
    if args.mcp_server_command:
        command, *command_args = shlex.split(args.mcp_server_command)
        servers["gmail"].update(command=command, args=command_args)
    for server in servers.values():
        server["read_timeout_seconds"] = args.mcp_request_timeout
    return config


def declare_agents(config_path: Path, args) -> FastAgent:
    fast = FastAgent(
        "Local Multi-Agent Orchestrator",
        config_path=str(config_path),
        parse_cli_args=False,
        quiet=True,
        noenv=True,
    )
    params = RequestParams(
        max_iterations=20,
        maxTokens=args.num_predict,
        temperature=0.7,
        top_p=0.8,
        metadata={"reasoning_effort": "none"},
        use_history=True,
        parallel_tool_calls=False,
        streaming_timeout=args.timeout,
    )
    common = {
        "use_history": True,
        "request_params": params,
        "skills": [],
        "resources": {},
        "prompts": {},
    }
    root = Path(args.workdir).resolve()
    register_filesystem_agent(fast, root, common)

    workers = ["filesystem"]
    if args.mcp_account:
        workers.append("gmail")
        register_gmail_agent(fast, args.mcp_account, common)

    register_orchestrator_agent(fast, workers, args.timeout, common)

    return fast


def reset_agent_history(agents) -> None:
    """Share framework history inside a turn, then discard it between HTTP requests."""
    for name in ("orchestrator", "filesystem", "gmail"):
        agent = agents.get_agent(name)
        if agent is not None:
            agent.load_message_history([])


@asynccontextmanager
async def agent_session(args):
    """Use FastAgent's context manager for both MCP processes and all three agents."""
    Path(args.workdir).mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="multi-agent-config-") as directory:
        config_path = Path(directory) / "fast-agent.yaml"
        config_path.write_text(yaml.safe_dump(configured_yaml(args)))
        fast = declare_agents(config_path, args)
        async with AsyncExitStack() as stack:
            async with asyncio.timeout(args.mcp_startup_timeout):
                app = await stack.enter_async_context(fast.run())
            if args.mcp_account:
                app.gmail.tool_runner_hooks = ToolRunnerHooks(
                    before_tool_call=GmailPolicy(args.mcp_account).before_tool_call
                )
            yield app
