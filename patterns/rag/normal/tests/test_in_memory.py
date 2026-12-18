"""Exercise the real local models, including Qwen's tool call."""

from in_memory import build_retriever
from in_memory_rag_agent import ask
from langchain_core.messages import ToolMessage


def test_one_section_per_policy():
    sections = build_retriever().invoke("library", k=6)
    assert len(sections) == 6
    for doc in sections:
        heading = doc.metadata["dl_meta"]["headings"][-1]
        assert doc.page_content.splitlines()[0] == heading


def test_spanish_query_retrieves_english_opening_hours():
    documents = build_retriever().invoke("¿A qué hora abre la biblioteca?")
    assert documents[0].metadata["dl_meta"]["headings"][-1] == "Opening hours"


def test_agent_looks_up_the_fee():
    question = "How much does it cost to become a member?"
    messages = ask(build_retriever(), question)
    result = next(m for m in messages if isinstance(m, ToolMessage))
    assert result.name == "search_library"
    assert result.artifact[0].metadata["dl_meta"]["headings"][-1] == "Membership"
    assert "25" in messages[-1].text


def test_agent_acknowledges_missing_information():
    question = "Does the library have a swimming pool?"
    messages = ask(build_retriever(), question)
    assert any(isinstance(m, ToolMessage) for m in messages)
    assert "don't know" in messages[-1].text.lower()
