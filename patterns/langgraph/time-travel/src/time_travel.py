"""Fork a saved library notice before the final formatting step."""

from typing import NotRequired, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph


class NoticeState(TypedDict):
    branch: str
    closing_time: str
    title: NotRequired[str]
    notice: NotRequired[str]


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(NoticeState)
    graph.add_node("prepare", _prepare)
    graph.add_node("format_notice", _format_notice)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "format_notice")
    graph.add_edge("format_notice", END)
    # Save the state after each step for the lifetime of this graph.
    return graph.compile(checkpointer=InMemorySaver())


def _prepare(state: NoticeState) -> dict[str, str]:
    return {"title": f"{state['branch']} Library"}


def _format_notice(state: NoticeState) -> dict[str, str]:
    return {"notice": f"{state['title']} | We close at {state['closing_time']} today."}


def main() -> None:
    graph = build_graph()
    thread = {"configurable": {"thread_id": "library"}}
    original = graph.invoke({"branch": "Central", "closing_time": "5 PM"}, thread)
    print("Original:", original["notice"])

    # snapshot.next names the nodes waiting to run at that point in history.
    checkpoint = next(
        snapshot
        for snapshot in graph.get_state_history(thread)
        if snapshot.next == ("format_notice",)
    )
    # Fork the saved state. Passing None resumes from the fork without starting over.
    fork = graph.update_state(checkpoint.config, {"closing_time": "7 PM"})
    revised = graph.invoke(None, fork)
    print("Fork:", revised["notice"])


if __name__ == "__main__":
    main()
