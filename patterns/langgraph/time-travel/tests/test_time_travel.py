"""Verify the fork resumes after prepare and preserves the original checkpoint."""

from time_travel import build_graph


def test_fork_changes_only_the_new_branch():
    graph = build_graph()
    thread = {"configurable": {"thread_id": "test"}}
    graph.invoke({"branch": "Central", "closing_time": "5 PM"}, thread)
    original = graph.get_state(thread)
    checkpoint = next(
        snapshot
        for snapshot in graph.get_state_history(thread)
        if snapshot.next == ("format_notice",)
    )

    fork = graph.update_state(checkpoint.config, {"closing_time": "7 PM"})
    steps = list(graph.stream(None, fork, stream_mode="updates"))

    assert steps == [
        {"format_notice": {"notice": "Central Library | We close at 7 PM today."}}
    ]
    assert (
        graph.get_state(original.config).values["notice"]
        == "Central Library | We close at 5 PM today."
    )
