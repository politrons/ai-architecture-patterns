"""Read the table left by postgres.py without running main() again."""

from langchain_core.messages import ToolMessage
from langchain_postgres import PGVectorStore
from postgres import TABLE, _connect
from postgres_rag_agent import EMBEDDINGS, ask


def test_agent_queries_the_existing_table():
    store = PGVectorStore.create_sync(
        engine=_connect(), table_name=TABLE, embedding_service=EMBEDDINGS
    )
    retriever = store.as_retriever(search_kwargs={"k": 2})
    question = "How long can I keep a book?"
    messages = ask(retriever, question)
    result = next(m for m in messages if isinstance(m, ToolMessage))
    assert result.name == "search_library"
    assert result.artifact[0].metadata["dl_meta"]["headings"][-1] == "Book loans"
    assert "14" in messages[-1].text
