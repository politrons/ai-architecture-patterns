"""Integration test against the running local proxy."""

import httpx
import pytest

from fallback import ENV_FILE, translate


def test_missing_primary_falls_back_to_qwen():
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    try:
        response = translate("Buenos días.")
    except httpx.ConnectError:
        pytest.skip("Start ./gateway.sh first")
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"].strip()
    assert response.headers["x-litellm-attempted-fallbacks"] == "1"
    assert response.headers["x-litellm-model-name"] == "ollama_chat/qwen3.5:latest"
