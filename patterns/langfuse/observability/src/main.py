"""Chat with the library agent in one Langfuse session and rate each answer."""

from pathlib import Path
from uuid import uuid4

from docling.chunking import HierarchicalChunker
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_docling import DoclingLoader
from langfuse import get_client

from library_rag_agent import EMBEDDINGS, ask, build_agent, record_feedback

USER_ID = "reader-42"


def build_retriever() -> BaseRetriever:
    store = InMemoryVectorStore.from_documents(_load_sections(), EMBEDDINGS)
    return store.as_retriever(search_kwargs={"k": 2})


def _load_sections() -> list[Document]:
    handbook = Path(__file__).resolve().parents[1] / "documents" / "library.md"
    return DoclingLoader(file_path=str(handbook), chunker=HierarchicalChunker()).load()


def main() -> None:
    langfuse = get_client()
    agent = build_agent(build_retriever())
    session_id = f"library-{uuid4().hex[:8]}"
    print(f"Session {session_id}. Press Enter on an empty question to finish.")
    while question := input("\nAsk the library: ").strip():
        messages, trace_id = ask(agent, question, session_id, USER_ID)
        for message in messages:
            message.pretty_print()
        print(f"Trace: {langfuse.get_trace_url(trace_id=trace_id)}")
        rating = input("Was this helpful? [y/n, Enter to skip] ").strip().lower()
        if rating in ("y", "n"):
            record_feedback(trace_id, helpful=rating == "y")
    # Send pending traces and feedback to Langfuse before the CLI exits.
    langfuse.flush()
    print(f"Open Sessions in Langfuse and look for {session_id}.")


if __name__ == "__main__":
    main()
