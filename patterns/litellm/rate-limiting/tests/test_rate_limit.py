"""Integration test against the running local proxy with a fresh quota."""

import httpx
import pytest

from rate_limit import ENV_FILE, translate


def test_second_request_exceeds_quota():
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    try:
        response = translate("Buenos días.")
    except httpx.ConnectError:
        pytest.skip("Start ./gateway.sh first")
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"].strip()
    assert translate("Buenas noches.").status_code == 429
