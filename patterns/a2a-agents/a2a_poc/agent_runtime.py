from __future__ import annotations

import copy
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx
from a2a.client.client import ClientConfig
from a2a.client.client_factory import ClientFactory
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.rest_routes import create_rest_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCard,
    Message,
    Part,
    Role,
    SendMessageRequest,
    Task,
    TaskState,
    TaskStatus,
)
from a2a.utils.constants import TransportProtocol
from fastapi import FastAPI
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.timestamp_pb2 import Timestamp

from .config import AgentConfig
from .ollama import OllamaError, chat_with_ollama
from .scoring import best_skill_for_card, score_text_for_card


LOGGER = logging.getLogger("uvicorn.error")


def utc_timestamp() -> Timestamp:
    timestamp = Timestamp()
    timestamp.FromDatetime(datetime.now(timezone.utc))
    return timestamp


def first_text_from_parts(parts: list[dict[str, Any]]) -> str:
    for part in parts:
        text = part.get("text")
        if text:
            return str(text)
    return ""


def response_text(response_json: dict[str, Any]) -> str:
    task_parts = (
        response_json.get("task", {})
        .get("status", {})
        .get("message", {})
        .get("parts", [])
    )
    message_parts = response_json.get("message", {}).get("parts", [])
    return first_text_from_parts(task_parts) or first_text_from_parts(message_parts)


def prompt_preview(text: str, max_length: int = 120) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_length:
        return compact
    return f"{compact[: max_length - 3]}..."


def protobuf_to_dict(message: Any) -> dict[str, Any]:
    return MessageToDict(message)


class AgentRuntime(AgentExecutor):
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.card = self._build_agent_card_dict()
        self.agent_card = ParseDict(self.card, AgentCard(), ignore_unknown_fields=True)
        self._peer_cards: dict[str, dict[str, Any]] = {}

    def _build_agent_card_dict(self) -> dict[str, Any]:
        card = copy.deepcopy(self.config.card)
        card["supportedInterfaces"] = [
            {
                "url": self.config.base_url,
                "protocolBinding": "HTTP+JSON",
                "protocolVersion": "1.0",
            }
        ]
        card.setdefault("capabilities", {"streaming": False, "pushNotifications": False})
        card.setdefault("defaultInputModes", ["text/plain"])
        card.setdefault("defaultOutputModes", ["text/plain"])
        return card

    async def get_peer_card(self, peer_base_url: str) -> dict[str, Any] | None:
        if peer_base_url in self._peer_cards:
            return self._peer_cards[peer_base_url]

        url = f"{peer_base_url.rstrip('/')}/.well-known/agent-card.json"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url)
                response.raise_for_status()
        except httpx.HTTPError:
            return None

        card = response.json()
        self._peer_cards[peer_base_url] = card
        return card

    async def _pick_peer_for_text(
        self,
        *,
        text: str,
        visited_agents: set[str],
        local_score: float,
    ) -> tuple[str, dict[str, Any], float, str | None] | None:
        best_url: str | None = None
        best_card: dict[str, Any] | None = None
        best_score = local_score
        best_skill: str | None = None

        for peer_url in self.config.peers:
            card = await self.get_peer_card(peer_url)
            if not card:
                LOGGER.warning(
                    "%s could not read peer Agent Card from %s; skipping peer routing.",
                    self.card["name"],
                    peer_url,
                )
                continue
            peer_name = str(card.get("name", ""))
            if peer_name and peer_name in visited_agents:
                continue
            skill_name, score = best_skill_for_card(text, card)
            if score > best_score:
                best_score = score
                best_url = peer_url
                best_card = card
                best_skill = skill_name

        if best_url is None or best_card is None:
            return None
        return best_url, best_card, best_score, best_skill

    async def _delegate(
        self,
        *,
        message: Message,
        peer_card: dict[str, Any],
        hop_count: int,
        visited_agents: set[str],
    ) -> dict[str, Any] | None:
        delegated_message = protobuf_to_dict(message)
        metadata = delegated_message.setdefault("metadata", {})
        delegation = metadata.setdefault("delegation", {})
        delegation["hopCount"] = hop_count + 1
        delegation["visitedAgents"] = sorted(visited_agents | {self.card["name"]})

        peer_agent_card = ParseDict(
            peer_card,
            AgentCard(),
            ignore_unknown_fields=True,
        )
        request = SendMessageRequest(
            message=ParseDict(
                delegated_message,
                Message(),
                ignore_unknown_fields=True,
            )
        )

        try:
            async with httpx.AsyncClient(timeout=self.config.ollama.timeout_seconds) as client:
                client_config = ClientConfig(
                    streaming=False,
                    httpx_client=client,
                    supported_protocol_bindings=[TransportProtocol.HTTP_JSON.value],
                )
                a2a_client = ClientFactory(client_config).create(peer_agent_card)
                last_response: dict[str, Any] | None = None
                async for response in a2a_client.send_message(request):
                    last_response = MessageToDict(response)
                return last_response
        except Exception:
            return None

    def _build_system_prompt(self, local_skill: str | None) -> str:
        lines = [self.config.system_prompt.strip(), "", "Skills declared in Agent Card:"]
        for skill in self.card.get("skills", []):
            lines.append(
                f"- {skill.get('name')} ({skill.get('id')}): {skill.get('description')}"
            )
        if local_skill:
            lines.extend(["", f"Target skill for this request: {local_skill}"])
        lines.extend(
            [
                "",
                "Respond in a practical way and state assumptions when context is missing.",
            ]
        )
        return "\n".join(lines)

    def _build_agent_message(
        self,
        *,
        task_id: str,
        context_id: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        return Message(
            message_id=str(uuid4()),
            context_id=context_id,
            task_id=task_id,
            role=Role.ROLE_AGENT,
            parts=[Part(text=text, media_type="text/plain")],
            metadata=metadata or {},
        )

    def _build_task(
        self,
        *,
        task_id: str,
        context_id: str,
        user_message: Message,
        text: str,
        state: TaskState.ValueType = TaskState.TASK_STATE_COMPLETED,
        metadata: dict[str, Any] | None = None,
    ) -> Task:
        agent_message = self._build_agent_message(
            task_id=task_id,
            context_id=context_id,
            text=text,
            metadata=metadata,
        )
        status = TaskStatus(state=state, message=agent_message)
        status.timestamp.CopyFrom(utc_timestamp())

        return Task(
            id=task_id,
            context_id=context_id,
            status=status,
            history=[user_message, agent_message],
            metadata=metadata or {},
        )

    async def _build_response_task(
        self,
        *,
        user_message: Message,
        user_text: str,
        task_id: str,
        context_id: str,
    ) -> Task:
        message_dict = protobuf_to_dict(user_message)
        message_metadata = message_dict.get("metadata", {})
        delegation_meta = message_metadata.get("delegation", {})
        hop_count = int(delegation_meta.get("hopCount", 0))
        visited = set(delegation_meta.get("visitedAgents", []))
        visited.add(self.card["name"])

        local_skill, local_score = best_skill_for_card(user_text, self.card)
        LOGGER.info(
            "%s evaluated request routing: localSkill=%r localScore=%.2f hop=%s prompt=%r",
            self.card["name"],
            local_skill,
            local_score,
            hop_count,
            prompt_preview(user_text),
        )

        if self.config.delegation.enabled and hop_count < self.config.delegation.max_hops:
            peer_pick = await self._pick_peer_for_text(
                text=user_text,
                visited_agents=visited,
                local_score=local_score,
            )
            if peer_pick is not None:
                peer_url, peer_card, peer_score, peer_skill = peer_pick
                LOGGER.info(
                    (
                        "Routing decision: %s will delegate to %s because peerSkill=%r "
                        "peerScore=%.2f is higher than localSkill=%r localScore=%.2f."
                    ),
                    self.card["name"],
                    peer_card.get("name", peer_url),
                    peer_skill,
                    peer_score,
                    local_skill,
                    local_score,
                )
                delegated_response = await self._delegate(
                    message=user_message,
                    peer_card=peer_card,
                    hop_count=hop_count,
                    visited_agents=visited,
                )
                if delegated_response and ("task" in delegated_response or "message" in delegated_response):
                    LOGGER.info(
                        "Delegation completed: %s received a response from %s.",
                        self.card["name"],
                        peer_card.get("name", peer_url),
                    )
                    trace = {
                        "servedBy": peer_card.get("name"),
                        "servedBySkill": peer_skill,
                        "delegatedBy": self.card["name"],
                        "routing": {
                            "localScore": local_score,
                            "peerScore": peer_score,
                        },
                    }
                    return self._build_task(
                        task_id=task_id,
                        context_id=context_id,
                        user_message=user_message,
                        text=response_text(delegated_response),
                        metadata=trace,
                    )
                LOGGER.warning(
                    "Delegation failed: %s could not delegate to %s; falling back to local model %s.",
                    self.card["name"],
                    peer_card.get("name", peer_url),
                    self.config.ollama.model,
                )
            else:
                LOGGER.info(
                    (
                        "Routing decision: %s will answer locally because no peer skill "
                        "scored higher than localSkill=%r localScore=%.2f."
                    ),
                    self.card["name"],
                    local_skill,
                    local_score,
                )
        elif self.config.delegation.enabled:
            LOGGER.info(
                "Routing decision: %s will answer locally because max_hops=%s was reached.",
                self.card["name"],
                self.config.delegation.max_hops,
            )

        system_prompt = self._build_system_prompt(local_skill)
        try:
            answer = await chat_with_ollama(
                config=self.config.ollama,
                system_prompt=system_prompt,
                user_prompt=user_text,
            )
            return self._build_task(
                task_id=task_id,
                context_id=context_id,
                user_message=user_message,
                text=answer,
                metadata={
                    "servedBy": self.card["name"],
                    "servedByModel": self.config.ollama.model,
                    "servedBySkill": local_skill,
                    "localScore": score_text_for_card(user_text, self.card),
                },
            )
        except OllamaError as exc:
            return self._build_task(
                task_id=task_id,
                context_id=context_id,
                user_message=user_message,
                text=f"Agent failed while using Ollama: {exc!s}",
                state=TaskState.TASK_STATE_FAILED,
                metadata={"servedBy": self.card["name"]},
            )

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        user_message = context.message
        if user_message is None:
            raise ValueError("A2A request did not include a message.")

        task_id = context.task_id or user_message.task_id or str(uuid4())
        context_id = context.context_id or user_message.context_id or str(uuid4())
        response_task = await self._build_response_task(
            user_message=user_message,
            user_text=context.get_user_input(),
            task_id=task_id,
            context_id=context_id,
        )
        await event_queue.enqueue_event(response_task)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        task_id = context.task_id or str(uuid4())
        context_id = context.context_id or str(uuid4())
        message = self._build_agent_message(
            task_id=task_id,
            context_id=context_id,
            text="Task cancellation was requested.",
        )
        status = TaskStatus(state=TaskState.TASK_STATE_CANCELED, message=message)
        status.timestamp.CopyFrom(utc_timestamp())
        await event_queue.enqueue_event(
            Task(id=task_id, context_id=context_id, status=status, history=[message])
        )


def create_app(runtime: AgentRuntime) -> FastAPI:
    app = FastAPI(title=runtime.card["name"], version=runtime.card.get("version", "1.0.0"))
    request_handler = DefaultRequestHandler(
        agent_executor=runtime,
        task_store=InMemoryTaskStore(),
        agent_card=runtime.agent_card,
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.router.routes.extend(create_agent_card_routes(runtime.agent_card))
    app.router.routes.extend(create_rest_routes(request_handler))

    return app
