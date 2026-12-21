"""Verify dynamic dispatch and a single reduction for different input sizes."""

import ollama
import pytest

from map_reduce import build_graph


@pytest.mark.parametrize("notices", [["Hours"], ["Hours", "Loans", "Fees", "Events"]])
def test_one_worker_per_notice_and_one_digest(monkeypatch, notices):
    # Test double: echo the input so every worker's contribution is identifiable.
    def generate(**kwargs):
        return ollama.GenerateResponse(response=kwargs["prompt"])

    monkeypatch.setattr(ollama, "generate", generate)
    steps = list(build_graph().stream({"notices": notices}, stream_mode="updates"))
    assert [list(step) for step in steps] == [["summarize"]] * len(notices) + [
        ["combine"]
    ]
    digest = steps[-1]["combine"]["digest"]
    assert sorted(digest.splitlines()) == sorted(f"- {notice}" for notice in notices)
