"""Route a library question to one answer node using LangGraph and local Qwen."""

import json
from typing import NotRequired, TypedDict

import ollama
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph


class LibraryState(TypedDict):
    question: str
    topic: NotRequired[str]
    answer: NotRequired[str]


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(LibraryState)
    graph.add_node("classify", _classify)
    graph.add_node("opening_hours", _opening_hours)
    graph.add_node("membership_fee", _membership_fee)
    graph.add_node("help", _help)

    graph.add_edge(START, "classify")
    # After classify updates the state, LangGraph uses the topic to select one node.
    graph.add_conditional_edges(
        "classify",
        lambda state: state["topic"],
        {"hours": "opening_hours", "price": "membership_fee", "other": "help"},
    )
    graph.add_edge("opening_hours", END)
    graph.add_edge("membership_fee", END)
    graph.add_edge("help", END)
    return graph.compile()


def _classify(state: LibraryState) -> dict[str, str]:
    # Ollama constrains Qwen's reply to one JSON string. LangGraph merges the topic into state.
    response = ollama.chat(
        model="qwen3.5:latest",
        messages=[
            {
                "role": "system",
                "content": (
                    "Classify the library question. Choose hours for opening times, "
                    "price for the membership fee, or other for anything else."
                ),
            },
            {"role": "user", "content": state["question"]},
        ],
        format={"type": "string", "enum": ["hours", "price", "other"]},
        options={"temperature": 0},
        think=False,
    )
    return {"topic": json.loads(response.message.content)}


def _opening_hours(state: LibraryState) -> dict[str, str]:
    return {"answer": "The library opens Monday through Friday from 9 AM to 5 PM."}


def _membership_fee(state: LibraryState) -> dict[str, str]:
    return {"answer": "Annual library membership costs 25 euros."}


def _help(state: LibraryState) -> dict[str, str]:
    return {"answer": "I can help with opening hours or the membership fee."}


def main() -> None:
    graph = build_graph()
    while question := input("Ask a library question (Enter to exit): ").strip():
        # Each update shows the node that ran and only the fields it wrote.
        for update in graph.stream({"question": question}, stream_mode="updates"):
            print(update)


if __name__ == "__main__":
    main()
