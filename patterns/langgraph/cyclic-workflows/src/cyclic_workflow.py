"""Revise a library notice one update at a time with LangGraph and local Qwen."""

from typing import TypedDict

import ollama
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph


class NoticeState(TypedDict):
    notice: str
    pending: list[str]


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(NoticeState)
    graph.add_node("revise", _revise)

    graph.add_conditional_edges(START, _next_step)
    # After revise finishes, LangGraph calls _next_step with the updated state to repeat or stop.
    graph.add_conditional_edges("revise", _next_step)
    return graph.compile()


def _next_step(state: NoticeState) -> str:
    return "revise" if state["pending"] else END


def _revise(state: NoticeState) -> NoticeState:
    update, *remaining = state["pending"]
    response = ollama.generate(
        model="qwen3.5:latest",
        system="Apply the update to the notice. Keep all other facts. Return only the revised English notice.",
        prompt=f"Notice: {state['notice']}\nUpdate: {update}",
        think=False,
        options={"temperature": 0},
    )
    # Each trip around the cycle consumes one update and carries the revised text forward.
    return {"notice": response.response, "pending": remaining}


def main() -> None:
    graph = build_graph()
    initial: NoticeState = {
        "notice": "The library closes at 5 PM today.",
        "pending": [
            "Change the closing time to 6 PM.",
            "Add that the study rooms are closed today.",
            "Change the closing time to 7 PM.",
        ],
    }
    # LangGraph runs the loop. The stream shows the initial state and each revision.
    for state in graph.stream(initial, stream_mode="values"):
        print(f"Pending: {len(state['pending'])} | {state['notice']}")


if __name__ == "__main__":
    main()
