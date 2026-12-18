"""Index the handbook in RAM and ask the library agent one question."""

from pathlib import Path

from docling.chunking import HierarchicalChunker
from in_memory_rag_agent import EMBEDDINGS, ask
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_docling import DoclingLoader


def build_retriever() -> BaseRetriever:
    store = InMemoryVectorStore.from_documents(_load_sections(), EMBEDDINGS)
    # The retriever embeds each query and returns the two closest sections.
    return store.as_retriever(search_kwargs={"k": 2})


def _load_sections() -> list[Document]:
    # Docling keeps the heading in the text and in metadata["dl_meta"]["headings"].
    handbook = Path(__file__).resolve().parents[1] / "documents" / "library.md"
    return DoclingLoader(file_path=str(handbook), chunker=HierarchicalChunker()).load()


if __name__ == "__main__":
    question = input("Ask the library: ")
    for message in ask(build_retriever(), question):
        message.pretty_print()
