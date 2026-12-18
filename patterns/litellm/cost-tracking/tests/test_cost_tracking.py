"""Check LiteLLM's cost estimate against the configured token rates."""

import httpx
import pytest
import yaml

from translate import ENV_FILE, translate


def test_translation_cost():
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    try:
        response = translate("Buenos días.")
    except httpx.ConnectError:
        pytest.skip("Start ./gateway.sh first")
    response.raise_for_status()
    rates = yaml.safe_load(ENV_FILE.with_name("config.yaml").read_text())["model_list"][
        0
    ]["model_info"]
    usage = response.json()["usage"]
    expected = (
        usage["prompt_tokens"] * rates["input_cost_per_token"]
        + usage["completion_tokens"] * rates["output_cost_per_token"]
    )
    assert expected > 0
    assert float(response.headers["x-litellm-response-cost"]) == pytest.approx(expected)
