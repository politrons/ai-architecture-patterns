"""Check real framework declarations without external model calls."""

import pytest
import yaml

from agent_setup import configured_yaml, declare_agents
from multi_agent_server import parse_args


@pytest.mark.parametrize(
    "account,workers", [("", ["filesystem"]), ("work", ["filesystem", "gmail"])]
)
def test_framework_owns_delegation_and_shared_turn_history(
    tmp_path, monkeypatch, account, workers
):
    monkeypatch.setenv("ENV_FILE", str(tmp_path / "absent.env"))
    args = parse_args(
        [
            "--workdir",
            str(tmp_path / "allowed"),
            "--mcp-account",
            account,
            "--model",
            "test-model",
            "--ollama",
            "http://localhost:11434",
        ]
    )
    config = configured_yaml(args)
    assert config["generic"]["base_url"] == "http://localhost:11434/v1"
    assert config["mcp"]["servers"]["filesystem"]["args"][-1] == args.workdir
    assert config["mcp"]["servers"]["filesystem"]["cwd"] == args.workdir
    assert (
        "@modelcontextprotocol/server-filesystem@2026.1.14"
        in config["mcp"]["servers"]["filesystem"]["args"]
    )
    assert config["mcp"]["servers"]["gmail"]["args"] == [
        "-y",
        "google-workspace-mcp@2.4.0",
        "serve",
    ]
    path = tmp_path / "fast-agent.yaml"
    path.write_text(yaml.safe_dump(config))
    fast = declare_agents(path, args)
    assert fast.agents["orchestrator"]["child_agents"] == workers
    assert fast.agents["orchestrator"]["config"].servers == []
    options = fast.agents["orchestrator"]["agents_as_tools_options"]
    assert options["history_source"] == "orchestrator"
    assert options["history_merge_target"] == "child"
    for data in fast.agents.values():
        assert data["config"].use_history is True
        assert data["config"].default_request_params.parallel_tool_calls is False
