"""Use the same Elasticsearch index for dense and keyword retrieval."""

from elastic import _build_retriever, _vector_store
from hybrid_rag_agent import ask
from langchain_core.messages import ToolMessage


def test_hybrid_ranks_the_right_policy_first():
    hybrid = _build_retriever(_vector_store())
    for code in ["REF-2026-042", "REF-2026-043"]:
        documents = hybrid.invoke(code)
        assert code in documents[0].page_content
        assert len({doc.page_content for doc in documents}) == len(documents)


def test_agent_answers_from_the_requested_policy():
    question = "What does REF-2026-042 specify?"
    messages = ask(_build_retriever(_vector_store()), question)
    result = next(m for m in messages if isinstance(m, ToolMessage))
    assert result.name == "search_library"
    assert result.artifact[0].metadata["dl_meta"]["headings"][-1] == "Lost books"
    assert "30" in messages[-1].text
