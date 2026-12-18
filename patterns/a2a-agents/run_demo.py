from __future__ import annotations

import argparse
import asyncio
import json
from uuid import uuid4

import httpx
from a2a.client.card_resolver import A2ACardResolver
from a2a.client.client import ClientConfig
from a2a.client.client_factory import ClientFactory
from a2a.types import Message, Part, Role, SendMessageRequest
from a2a.utils.constants import TransportProtocol
from google.protobuf.json_format import MessageToDict


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run A2A delegation demo with 2 agents.")
    parser.add_argument("--prompt", required=True, help="User prompt to send.")
    parser.add_argument(
        "--agents",
        default="http://127.0.0.1:8001,http://127.0.0.1:8002",
        help="Comma-separated base URLs of A2A agents.",
    )
    parser.add_argument(
        "--entry-agent",
        default="",
        help="If set, send first request to this agent and let delegation happen there.",
    )
    parser.add_argument(
        "--show-cards",
        action="store_true",
        help="Print discovered agent cards before sending the message.",
    )
    return parser.parse_args()


async def send_message(
    factory: ClientFactory,
    *,
    agent_card,
    base_url: str,
    prompt: str,
) -> dict:
    client = factory.create(agent_card)
    request = SendMessageRequest(
        message=Message(
            message_id=str(uuid4()),
            role=Role.ROLE_USER,
            parts=[Part(text=prompt, media_type="text/plain")],
            metadata={
                "source": "run_demo.py",
                "delegation": {"hopCount": 0, "visitedAgents": []},
            },
        )
    )
    last_response: dict | None = None
    async for response in client.send_message(request):
        last_response = MessageToDict(response)
    if last_response is None:
        raise RuntimeError(f"No A2A response was received from {base_url}.")
    return last_response


def extract_text(response_json: dict) -> str:
    task_parts = (
        response_json.get("task", {})
        .get("status", {})
        .get("message", {})
        .get("parts", [])
    )
    message_parts = response_json.get("message", {}).get("parts", [])
    parts = task_parts or message_parts
    for part in parts:
        if part.get("text"):
            return str(part["text"])
    return ""


async def main_async() -> None:
    args = parse_args()
    agent_urls = [u.strip() for u in args.agents.split(",") if u.strip()]
    entry_agent = args.entry_agent.strip()
    if entry_agent and entry_agent not in agent_urls:
        agent_urls.append(entry_agent)

    if not agent_urls:
        raise ValueError("No agents were provided.")

    async with httpx.AsyncClient(timeout=120.0) as http_client:
        client_config = ClientConfig(
            streaming=False,
            httpx_client=http_client,
            supported_protocol_bindings=[TransportProtocol.HTTP_JSON.value],
        )
        factory = ClientFactory(client_config)
        cards_by_url: dict[str, object] = {}
        for url in agent_urls:
            try:
                resolver = A2ACardResolver(http_client, url)
                cards_by_url[url] = await resolver.get_agent_card()
            except Exception as exc:
                print(f"[WARN] Could not read Agent Card from {url}: {exc!s}")

        if not cards_by_url:
            raise RuntimeError("Could not discover any Agent Card.")

        if args.show_cards:
            print(
                json.dumps(
                    {url: MessageToDict(card) for url, card in cards_by_url.items()},
                    indent=2,
                    ensure_ascii=False,
                )
            )

        chosen_url = entry_agent
        if not chosen_url:
            chosen_url = next(url for url in agent_urls if url in cards_by_url)

        response_json = await send_message(
            factory,
            agent_card=cards_by_url[chosen_url],
            base_url=chosen_url,
            prompt=args.prompt,
        )
        answer = extract_text(response_json)
        task_metadata = (
            response_json.get("task", {})
            .get("status", {})
            .get("message", {})
            .get("metadata", {})
        )

    print(f"Entry agent: {chosen_url}")
    print("Response:")
    print(answer)
    print("Execution metadata:")
    print(json.dumps(task_metadata, indent=2, ensure_ascii=False))


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
