from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from a2a.types import Message, Part, Role
from google.protobuf.json_format import MessageToDict

import a2a_poc.agent_runtime as runtime_module
from a2a_poc.agent_runtime import AgentRuntime
from a2a_poc.config import load_agent_config


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_runtime(config_name: str) -> AgentRuntime:
    return AgentRuntime(load_agent_config(PROJECT_ROOT / "configs" / config_name))


def user_message(prompt: str, visited_agents: list[str] | None = None) -> Message:
    return Message(
        message_id="eval-user-message",
        role=Role.ROLE_USER,
        parts=[Part(text=prompt, media_type="text/plain")],
        metadata={
            "source": "evaluation-harness",
            "delegation": {
                "hopCount": 0,
                "visitedAgents": visited_agents or [],
            },
        },
    )


def text_from_task(task_dict: dict[str, Any]) -> str:
    parts = task_dict["status"]["message"]["parts"]
    return next(part["text"] for part in parts if "text" in part)


def message_metadata(task_dict: dict[str, Any]) -> dict[str, Any]:
    return task_dict["status"]["message"].get("metadata", {})


def test_finops_delegates_writing_request_to_comms(monkeypatch) -> None:
    async def run_case() -> None:
        finops = load_runtime("finops_agent.json")
        comms = load_runtime("comms_agent.json")
        finops._peer_cards["http://127.0.0.1:8002"] = comms.card

        async def fake_delegate(**kwargs: Any) -> dict[str, Any]:
            assert kwargs["peer_card"]["name"] == "Comms Agent"
            assert kwargs["hop_count"] == 0
            assert kwargs["visited_agents"] == {"FinOps Agent"}
            return {
                "task": {
                    "status": {
                        "message": {
                            "parts": [
                                {
                                    "text": "Delegated Comms answer",
                                    "mediaType": "text/plain",
                                }
                            ]
                        }
                    }
                }
            }

        monkeypatch.setattr(finops, "_delegate", fake_delegate)

        prompt = "Write an executive email for leadership about the sales decline"
        task = await finops._build_response_task(
            user_message=user_message(prompt),
            user_text=prompt,
            task_id="eval-task",
            context_id="eval-context",
        )

        task_dict = MessageToDict(task)
        metadata = message_metadata(task_dict)
        assert task_dict["status"]["state"] == "TASK_STATE_COMPLETED"
        assert text_from_task(task_dict) == "Delegated Comms answer"
        assert metadata["servedBy"] == "Comms Agent"
        assert metadata["servedBySkill"] == "Writing and communication"
        assert metadata["delegatedBy"] == "FinOps Agent"
        assert metadata["routing"]["peerScore"] > metadata["routing"]["localScore"]

    asyncio.run(run_case())


def test_comms_delegates_financial_request_to_finops(monkeypatch) -> None:
    async def run_case() -> None:
        finops = load_runtime("finops_agent.json")
        comms = load_runtime("comms_agent.json")
        comms._peer_cards["http://127.0.0.1:8001"] = finops.card

        async def fake_delegate(**kwargs: Any) -> dict[str, Any]:
            assert kwargs["peer_card"]["name"] == "FinOps Agent"
            assert kwargs["hop_count"] == 0
            assert kwargs["visited_agents"] == {"Comms Agent"}
            return {
                "task": {
                    "status": {
                        "message": {
                            "parts": [
                                {
                                    "text": "Delegated FinOps answer",
                                    "mediaType": "text/plain",
                                }
                            ]
                        }
                    }
                }
            }

        monkeypatch.setattr(comms, "_delegate", fake_delegate)

        prompt = "Create a quarterly forecast with margin, ROI, budget and costs"
        task = await comms._build_response_task(
            user_message=user_message(prompt),
            user_text=prompt,
            task_id="eval-task",
            context_id="eval-context",
        )

        task_dict = MessageToDict(task)
        metadata = message_metadata(task_dict)
        assert task_dict["status"]["state"] == "TASK_STATE_COMPLETED"
        assert text_from_task(task_dict) == "Delegated FinOps answer"
        assert metadata["servedBy"] == "FinOps Agent"
        assert metadata["servedBySkill"] == "Financial KPI analysis"
        assert metadata["delegatedBy"] == "Comms Agent"
        assert metadata["routing"]["peerScore"] > metadata["routing"]["localScore"]

    asyncio.run(run_case())


def test_agent_answers_locally_when_own_skill_is_best(monkeypatch) -> None:
    async def run_case() -> None:
        finops = load_runtime("finops_agent.json")
        comms = load_runtime("comms_agent.json")
        finops._peer_cards["http://127.0.0.1:8002"] = comms.card

        async def fake_delegate(**kwargs: Any) -> dict[str, Any]:
            raise AssertionError("FinOps should not delegate this financial request.")

        async def fake_chat_with_ollama(**kwargs: Any) -> str:
            assert kwargs["config"].model == "llama3.2:3b"
            assert "ROI" in kwargs["user_prompt"]
            return "Local FinOps answer"

        monkeypatch.setattr(finops, "_delegate", fake_delegate)
        monkeypatch.setattr(runtime_module, "chat_with_ollama", fake_chat_with_ollama)

        prompt = "Calculate ROI and margin for this quarter"
        task = await finops._build_response_task(
            user_message=user_message(prompt),
            user_text=prompt,
            task_id="eval-task",
            context_id="eval-context",
        )

        task_dict = MessageToDict(task)
        metadata = message_metadata(task_dict)
        assert task_dict["status"]["state"] == "TASK_STATE_COMPLETED"
        assert text_from_task(task_dict) == "Local FinOps answer"
        assert metadata["servedBy"] == "FinOps Agent"
        assert metadata["servedByModel"] == "llama3.2:3b"
        assert metadata["servedBySkill"] == "Financial KPI analysis"

    asyncio.run(run_case())
