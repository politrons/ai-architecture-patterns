"""Translate a library notice into two languages in one LangGraph run."""

from typing import NotRequired, TypedDict

import ollama
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph


class NoticeState(TypedDict):
    notice: str
    spanish: NotRequired[str]
    french: NotRequired[str]
    announcement: NotRequired[str]


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(NoticeState)
    graph.add_node("translate_spanish", _translate_spanish)
    graph.add_node("translate_french", _translate_french)
    graph.add_node("combine", _combine)

    # Fan-out: both nodes start in the same step and read the original notice.
    graph.add_edge(START, "translate_spanish")
    graph.add_edge(START, "translate_french")

    # Fan-in: the list tells LangGraph to wait for both updates before running combine.
    graph.add_edge(["translate_spanish", "translate_french"], "combine")
    graph.add_edge("combine", END)
    return graph.compile()


def _translate_spanish(state: NoticeState) -> dict[str, str]:
    return {"spanish": _translate(state["notice"], "Spanish")}


def _translate_french(state: NoticeState) -> dict[str, str]:
    return {"french": _translate(state["notice"], "French")}


def _translate(notice: str, language: str) -> str:
    return ollama.generate(
        model="qwen3.5:latest",
        system=f"Translate the notice into {language}. Return only the translation.",
        prompt=notice,
        think=False,
        options={"temperature": 0},
    ).response


def _combine(state: NoticeState) -> dict[str, str]:
    # Separate state keys keep the output order independent of which node finishes first.
    return {"announcement": f"ES: {state['spanish']}\nFR: {state['french']}"}


def main() -> None:
    graph = build_graph()
    notice = "The library closes at 5 PM today."
    print(f"EN: {notice}")
    result = graph.invoke({"notice": notice})
    print(result["announcement"])


if __name__ == "__main__":
    main()
