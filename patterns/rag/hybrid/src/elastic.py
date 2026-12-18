"""Two retrieval strategies over the same Elasticsearch index."""

from pathlib import Path

from docling.chunking import HierarchicalChunker
from dotenv import dotenv_values
from hybrid_rag_agent import EMBEDDINGS, ask
from langchain_classic.retrievers.ensemble import EnsembleRetriever
from langchain_core.documents import Document
from langchain_docling import DoclingLoader
from langchain_elasticsearch import (
    BM25Strategy,
    DenseVectorStrategy,
    ElasticsearchStore,
)

ENV = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
INDEX = "library-sections-docling"


def _vector_store() -> ElasticsearchStore:
    return ElasticsearchStore(
        index_name=INDEX,
        es_url="http://127.0.0.1:19200",
        es_user="elastic",
        es_password=ENV["ELASTIC_PASSWORD"],
        embedding=EMBEDDINGS,
        strategy=DenseVectorStrategy(),
        # Keep Docling metadata in the returned document without indexing its 64-bit hash.
        metadata_mappings={"dl_meta": {"type": "object", "enabled": False}},
    )


def _build_retriever(vector_store: ElasticsearchStore) -> EnsembleRetriever:
    """Combine semantic search with BM25 keyword search on the same index.

    BM25 gives rare matching terms such as '042' more weight than shared terms
    such as 'REF', helping distinguish REF-2026-042 from REF-2026-043 when
    their passages have similar embeddings.
    """
    keywords_store = ElasticsearchStore(
        index_name=INDEX, client=vector_store.client, strategy=BM25Strategy()
    )
    # LangChain fuses both rankings using reciprocal rank fusion (RRF).
    vector_search = vector_store.as_retriever(search_kwargs={"k": 2})
    lexical_search = keywords_store.as_retriever(search_kwargs={"k": 2})

    return EnsembleRetriever(
        retrievers=[vector_search, lexical_search],
        weights=[0.4, 0.6],
    )

def _load_sections() -> list[Document]:
    # Docling keeps the heading in the text and in metadata["dl_meta"]["headings"].
    handbook = Path(__file__).resolve().parents[1] / "documents" / "library.md"
    return DoclingLoader(file_path=str(handbook), chunker=HierarchicalChunker()).load()


def main() -> None:
    vector_store = _vector_store()
    # add_documents recreates the demo index from the current handbook.
    vector_store.client.indices.delete(index=INDEX, ignore_unavailable=True)
    vector_store.add_documents(_load_sections())

    question = input("Ask the library: ")
    retriever = _build_retriever(vector_store)
    for message in ask(retriever, question):
        message.pretty_print()


if __name__ == "__main__":
    main()
