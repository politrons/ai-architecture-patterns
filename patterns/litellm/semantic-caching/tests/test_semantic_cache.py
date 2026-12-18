"""Integration test against LiteLLM, Ollama and Redis."""

from uuid import uuid4

import httpx
import pytest

from semantic_cache import ENV_FILE, QUESTIONS, ask


def test_only_the_paraphrase_reuses_the_answer():
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    namespace = uuid4().hex
    try:
        first, paraphrase, other = [ask(q, namespace) for q in QUESTIONS]
    except httpx.ConnectError:
        pytest.skip("Start ./gateway.sh first")

    assert "x-litellm-cache-key" not in first.headers
    assert "x-litellm-cache-key" in paraphrase.headers
    assert paraphrase.json()["id"] == first.json()["id"]
    assert "paris" in paraphrase.json()["choices"][0]["message"]["content"].lower()
    assert "x-litellm-cache-key" not in other.headers
    assert other.json()["id"] != first.json()["id"]
    assert "tokyo" in other.json()["choices"][0]["message"]["content"].lower()
