"""Index the handbook in PostgreSQL and ask the library agent one question."""

from pathlib import Path

from docling.chunking import HierarchicalChunker
from dotenv import dotenv_values
from langchain_core.documents import Document
from langchain_docling import DoclingLoader
from langchain_postgres import PGEngine, PGVectorStore
from postgres_rag_agent import EMBEDDINGS, ask
from sqlalchemy import URL

TABLE = "library_sections"
ENV = dotenv_values(Path(__file__).resolve().parents[1] / ".env")

def _connect() -> PGEngine:
    url = URL.create(
        "postgresql+psycopg",
        username="rag",
        password=ENV["POSTGRES_PASSWORD"],
        host="127.0.0.1",
        port=55433,
        database="library",
    )
    return PGEngine.from_connection_string(url)


def _load_sections() -> list[Document]:
    # Docling keeps the heading in the text and in metadata["dl_meta"]["headings"].
    handbook = Path(__file__).resolve().parents[1] / "documents" / "library.md"
    return DoclingLoader(file_path=str(handbook), chunker=HierarchicalChunker()).load()


def main() -> None:
    postgres_engine = _connect()
    # Rebuild the demo table on every run. Nomic produces 768 values per section.
    postgres_engine.init_vectorstore_table(TABLE, vector_size=768, overwrite_existing=True)
    vector_store = PGVectorStore.create_sync(
        engine=postgres_engine, table_name=TABLE, embedding_service=EMBEDDINGS
    )
    ids = vector_store.add_documents(_load_sections())
    print(f"Indexed {len(ids)} sections in PostgreSQL.")

    question = input("Ask the library: ")
    retriever = vector_store.as_retriever(search_kwargs={"k": 2})
    for message in ask(retriever, question):
        message.pretty_print()

if __name__ == "__main__":
    main()
