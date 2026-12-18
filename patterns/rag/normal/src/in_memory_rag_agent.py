"""LangChain RAG agent with in-memory vector search."""

from langchain.agents import create_agent
from langchain_core.messages import AnyMessage
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import create_retriever_tool
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langgraph.graph.state import CompiledStateGraph

EMBEDDINGS = OllamaEmbeddings(model="nomic-embed-text-v2-moe")


def ask(retriever: BaseRetriever, question: str) -> list[AnyMessage]:
    agent = _build_agent(retriever)
    result = agent.invoke({"messages": [("user", question)]})
    return result["messages"][1:]


def _build_agent(retriever: BaseRetriever) -> CompiledStateGraph:
    # LangChain turns the retriever into a tool. Qwen sees the text and
    # ToolMessage.artifact keeps the original documents for inspection.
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
