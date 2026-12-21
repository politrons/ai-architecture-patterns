"""Use a two-step translation workflow as one node in a library bulletin."""

from typing import NotRequired, TypedDict

import ollama
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph


class BulletinState(TypedDict):
    notice: str
    summary: NotRequired[str]
    bulletin: NotRequired[str]


class TranslationState(TypedDict):
    notice: str
    spanish: NotRequired[str]
    summary: NotRequired[str]


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(BulletinState)
    # The compiled child reads notice and shares summary. The full translation stays private.
    graph.add_node("process_notice", _build_translation_graph())
    graph.add_node("format_bulletin", _format_bulletin)
    graph.add_edge(START, "process_notice")
    graph.add_edge("process_notice", "format_bulletin")
    graph.add_edge("format_bulletin", END)
    return graph.compile()


def _build_translation_graph() -> CompiledStateGraph:
    child = StateGraph(TranslationState)
    child.add_node("translate", _translate)
    child.add_node("summarize", _summarize)
    child.add_edge(START, "translate")
    child.add_edge("translate", "summarize")
    child.add_edge("summarize", END)
    return child.compile()


def _translate(state: TranslationState) -> dict[str, str]:
    return {
        "spanish": _generate(
            "Translate into Spanish. Return only the translation.", state["notice"]
        )
    }


def _summarize(state: TranslationState) -> dict[str, str]:
    return {
        "summary": _generate(
            "Summarize in one short Spanish sentence. Keep the time in 24-hour format.",
            state["spanish"],
        )
    }


def _generate(instruction: str, text: str) -> str:
    return ollama.generate(
        model="qwen3.5:latest",
        system=instruction,
        prompt=text,
        think=False,
        options={"temperature": 0},
    ).response


def _format_bulletin(state: BulletinState) -> dict[str, str]:
    return {"bulletin": f"Biblioteca | {state['summary']}"}


def main() -> None:
    graph = build_graph()
    notice = "The library closes at 17:00 today for maintenance. Please finish your visit before then."
    result = graph.invoke({"notice": notice})
    print(result["bulletin"])


if __name__ == "__main__":
    main()
