"""Check the LangGraph cycle without starting Ollama."""

from unittest.mock import patch

from cyclic_workflow import build_graph


def test_each_revision_receives_the_previous_notice():
    # Test double: fixed replies make the state transitions independent of model wording.
    with patch("cyclic_workflow.ollama.generate") as generate:
        generate.return_value.response = "Closes at 6 PM."
        initial = {
            "notice": "Closes at 5 PM.",
            "pending": ["Close later.", "Add a greeting."],
        }
        states = build_graph().stream(initial, stream_mode="values")
        assert next(states) == initial
        assert next(states) == {
            "notice": "Closes at 6 PM.",
            "pending": ["Add a greeting."],
        }
        generate.return_value.response = "Hello! Closes at 6 PM."
        assert list(states) == [{"notice": "Hello! Closes at 6 PM.", "pending": []}]
        assert generate.call_count == 2
        assert "Closes at 6 PM." in generate.call_args.kwargs["prompt"]


def test_no_pending_updates_skips_the_model():
    initial = {"notice": "Closes at 5 PM.", "pending": []}
    # Test double: any model call here would mean the entry condition failed.
    with patch("cyclic_workflow.ollama.generate") as generate:
        assert build_graph().invoke(initial) == initial
        generate.assert_not_called()
