"""Library agent whose traces Langfuse groups by session and scores."""

from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AnyMessage
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import create_retriever_tool
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langfuse.langchain import CallbackHandler
from langgraph.graph.state import CompiledStateGraph

from langfuse import get_client

# The Langfuse client reads LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

EMBEDDINGS = OllamaEmbeddings(model="nomic-embed-text")


def ask(
    agent: CompiledStateGraph, question: str, session_id: str, user_id: str
) -> tuple[list[AnyMessage], str]:
    """Answer one question and return the agent messages and Langfuse trace ID.

    The Langfuse CallbackHandler implements the Observer pattern.

        LangChain agent
              ↓
        Execution events
              ↓
        CallbackHandler
              ↓
        OpenTelemetry
              ↓
        Langfuse

    Registering the handler in config["callbacks"] lets it observe model,
    tool and retriever events. It turns these events into nested observations
    in one trace, including token usage, latency and retrieved passages.
    After invoke() returns, last_trace_id identifies the trace for both
    the link and the user's feedback.
    """
    handler = CallbackHandler()
    result = agent.invoke(
        {"messages": [("user", question)]},
        config={
            "callbacks": [handler],
            "run_name": "library_agent",
            # Langfuse groups traces by session. Each invocation still gets its own trace.
            "metadata": {
                "langfuse_session_id": session_id,
                "langfuse_user_id": user_id,
            },
        },
    )
    return result["messages"][1:], handler.last_trace_id


def record_feedback(trace_id: str, helpful: bool) -> None:
    # Attach the user's rating to this answer, not the whole session.
    get_client().create_score(
        trace_id=trace_id, name="helpful", value=float(helpful), data_type="BOOLEAN"
    )


def build_agent(retriever: BaseRetriever) -> CompiledStateGraph:
    search_tool = create_retriever_tool(
        retriever,
        name="search_library",
        description=(
            "Required for every user question. Look up the library handbook. "
            "Pass the original question as query."
        ),
        response_format="content_and_artifact",
    )
    return create_agent(
        model=ChatOllama(model="qwen3.5:latest", temperature=0, reasoning=False),
        tools=[search_tool],
        system_prompt=(
            "You are the library search agent. Your first action MUST be a "
            "search_library tool call. Use the user's exact question as query. "
            "Never answer from memory. Once you have the search results, answer briefly "
            "using only those results. Cite the section heading. "
            "Missing information is not evidence of absence. If the passages do not "
            'explicitly answer the question, reply only with "I don\'t know."'
        ),
    )
