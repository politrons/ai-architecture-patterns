"""Verify concurrent dispatch and the single join without running Ollama."""

from threading import Barrier
from types import SimpleNamespace

import ollama

from parallel_execution import build_graph


def test_translations_overlap_and_combine_once(monkeypatch):
    both_started = Barrier(2)

    def generate(**kwargs):
        # Test double: neither call can finish until the other has started.
        assert kwargs["prompt"] == "Library"
        both_started.wait(timeout=5)
        return SimpleNamespace(
            response="Biblioteca" if "Spanish" in kwargs["system"] else "Bibliothèque"
        )

    monkeypatch.setattr(ollama, "generate", generate)
    updates = list(build_graph().stream({"notice": "Library"}, stream_mode="updates"))

    assert {node for update in updates[:2] for node in update} == {
        "translate_spanish",
        "translate_french",
    }
    assert updates[2:] == [
        {"combine": {"announcement": "ES: Biblioteca\nFR: Bibliothèque"}}
    ]
