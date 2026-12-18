"""Check FastAgent declarations from YAML without model or MCP calls."""

from inspect import signature

import pytest
import yaml
from fast_agent import FastAgent
from fast_agent.llm.model_factory import ModelFactory
from fast_agent.llm.provider_types import Provider

from agent_setup import CONFIG_PATH, declare_agents


@pytest.mark.parametrize("account", [None, "", "   "])
def test_gmail_account_is_required(tmp_path, account):
    config = yaml.safe_load(CONFIG_PATH.read_text())
    config["orchestrator"]["gmail_account"] = account
    path = tmp_path / "fast-agent.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="orchestrator.gmail_account"):
        declare_agents(path)


@pytest.mark.parametrize(
    "model", ["generic.qwen3.5:latest", "codexresponses.gpt-6-luna"]
)
def test_yaml_controls_agent_registration(tmp_path, monkeypatch, model):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CHAT_MODEL", "ignored")
    monkeypatch.setenv("MCP_GMAIL_ACCOUNT", "ignored")
    config = yaml.safe_load(CONFIG_PATH.read_text())
    config["default_model"] = model
    config["orchestrator"]["gmail_account"] = "work"
    config["mcp"]["servers"]["filesystem"]["cwd"] = "./allowed"
    config["server"]["port"] = 9001
    path = tmp_path / "fast-agent.yaml"
    original = yaml.safe_dump(config)
    path.write_text(original)

    if (
        model.startswith("codexresponses.")
        and "isolated" not in signature(FastAgent).parameters
    ):
        with pytest.raises(RuntimeError, match="requirements.txt"):
            declare_agents(path)
        return
    fast = declare_agents(path)
    assert path.read_text() == original
    assert fast.config["default_model"] == model
    assert fast.config["server"]["port"] == 9001
    assert (tmp_path / "allowed").is_dir()
    assert set(fast.agents) == {"filesystem", "gmail", "orchestrator"}
    gmail_server = fast.config["mcp"]["servers"]["gmail"]
    assert "--read-only" in gmail_server["args"]
    assert fast.agents["gmail"]["config"].tools["gmail"] == [
        "listGmailMessages",
        "searchGmail",
        "readGmailMessage",
    ]
    coordinator = fast.agents["orchestrator"]
    assert coordinator["child_agents"] == ["filesystem", "gmail"]
    assert coordinator["config"].servers == []
    options = coordinator["agents_as_tools_options"]
    assert options["history_source"] == "orchestrator"
    assert options["history_merge_target"] == "child"

    for name, agent in fast.agents.items():
        description = agent["config"].description
        assert description and description == agent["func"].__doc__
        assert description != agent["config"].instruction
        params = agent["config"].default_request_params
        expected_mode = "passthrough" if name == "gmail" else "postprocess"
        assert params.tool_result_mode == expected_mode
        assert agent["config"].use_history
        assert params.parallel_tool_calls is False
        if model.startswith("generic."):
            assert (
                params.model_dump(by_alias=True)["maxTokens"]
                == config["orchestrator"]["ollama"]["maxTokens"]
            )
        else:
            assert params.temperature is None and params.top_p is None
            assert not params.metadata

    if model.startswith("codexresponses."):
        gmail = ModelFactory.resolve_model_spec(fast.agents["gmail"]["config"].model)
        assert gmail.provider == Provider.CODEX_RESPONSES
        assert gmail.wire_model_name == "gpt-6-luna"
        assert fast.config["codexresponses"]["transport"] == "sse"
        assert gmail.model_config.ptc is False
