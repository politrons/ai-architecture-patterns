from __future__ import annotations

import httpx

from .config import OllamaConfig


class OllamaError(RuntimeError):
    """Raised when Ollama can't produce a response."""


async def chat_with_ollama(
    *,
    config: OllamaConfig,
    system_prompt: str,
    user_prompt: str,
) -> str:
    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "options": {"temperature": config.temperature},
    }
    url = f"{config.base_url.rstrip('/')}/api/chat"

    try:
        async with httpx.AsyncClient(timeout=config.timeout_seconds) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text.strip()
        message = (
            f"Failed to call Ollama model '{config.model}' at {url}: "
            f"{exc.response.status_code} {exc.response.reason_phrase}"
        )
        if detail:
            message = f"{message}. Response body: {detail}"
        raise OllamaError(message) from exc
    except httpx.HTTPError as exc:
        raise OllamaError(
            f"Failed to call Ollama model '{config.model}' at {url}: {exc!s}"
        ) from exc

    data = response.json()
    text = data.get("message", {}).get("content", "").strip()
    if not text:
        raise OllamaError("Ollama returned an empty message.content")
    return text
