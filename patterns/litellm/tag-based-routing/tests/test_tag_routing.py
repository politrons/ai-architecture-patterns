"""Integration test against the local LiteLLM gateway and Ollama."""

import httpx
import pytest

from tag_routing import ENV_FILE, translate


@pytest.mark.parametrize(
    ("tier", "model"),
    [
        ("standard", "ollama_chat/llama3.1:8b"),
        ("premium", "ollama_chat/qwen3.5:latest"),
    ],
)
def test_tag_selects_deployment(tier, model):
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    try:
        response = translate("Buenos días.", tier)
    except httpx.ConnectError:
        pytest.skip("Start ./gateway.sh first")
    assert response.status_code == 200
    assert response.headers["x-litellm-model-name"] == model
    assert response.json()["choices"][0]["message"]["content"].strip()
