"""Integration test against the running local proxy."""

import httpx
import pytest

from routing import ENV_FILE, translate


def test_translator_routes_to_llama():
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    try:
        response = translate("Buenos días.")
    except httpx.ConnectError:
        pytest.skip("Start ./gateway.sh first")
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"].strip()
    assert response.headers["x-litellm-model-name"] == "ollama_chat/llama3.1:8b"
