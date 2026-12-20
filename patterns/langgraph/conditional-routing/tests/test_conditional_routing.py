"""Exercise the actual graph with Qwen through local Ollama."""

import pytest

from conditional_routing import build_graph


@pytest.mark.parametrize(
    ("question", "topic", "node", "expected"),
    [
        ("When does the library close?", "hours", "opening_hours", "5 PM"),
        ("How much does membership cost?", "price", "membership_fee", "25 euros"),
        ("Can I reserve a study room?", "other", "help", "I can help"),
    ],
)
def test_only_the_selected_answer_node_runs(question, topic, node, expected):
    graph = build_graph()
    steps = list(graph.stream({"question": question}, stream_mode="updates"))

    assert len(steps) == 2
    assert steps[0] == {"classify": {"topic": topic}}
    assert list(steps[1]) == [node]
    assert expected in steps[1][node]["answer"]
