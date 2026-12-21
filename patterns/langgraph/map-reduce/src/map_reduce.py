"""Summarize a variable number of library notices in one LangGraph run."""

import operator
from typing import Annotated, NotRequired, TypedDict

import ollama
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send


class DigestState(TypedDict):
    notices: list[str]
    # LangGraph uses list addition to merge every worker's one-item update. This is the reducer.
    summaries: Annotated[list[str], operator.add]
    digest: NotRequired[str]


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(DigestState)
    graph.add_node("summarize", _summarize)
    graph.add_node("combine", _combine)
    graph.add_conditional_edges(START, _dispatch_notices)
    graph.add_edge("summarize", "combine")
    graph.add_edge("combine", END)
    return graph.compile()


def _dispatch_notices(state: DigestState) -> list[Send]:
    # Each Send schedules the same node with a single notice as its input.
    return [Send("summarize", notice) for notice in state["notices"]]


def _summarize(notice: str) -> dict[str, list[str]]:
    summary = ollama.generate(
        model="qwen3.5:latest",
        system="Summarize this library notice in one short English sentence. Keep numbers and times.",
        prompt=notice,
        think=False,
        options={"temperature": 0},
    ).response
    return {"summaries": [summary]}


def _combine(state: DigestState) -> dict[str, str]:
    return {"digest": "\n".join(f"- {summary}" for summary in state["summaries"])}


def main() -> None:
    graph = build_graph()
    notices = [
        "Because of maintenance, the library will close earlier than usual today at 5 PM.",
        "We are pleased to announce that members can now borrow books for up to 14 days.",
        "Please remember that the annual fee for library membership is 25 euros.",
    ]
    result = graph.invoke({"notices": notices})
    print(result["digest"])


if __name__ == "__main__":
    main()
