"""Ask Qwen a real question and read the trace back from the Langfuse API."""

import time

from langfuse import get_client

from library_rag_agent import ask, build_agent
from main import USER_ID, build_retriever


def test_trace_records_each_agent_step():
    question = "How much does it cost to become a member?"
    agent = build_agent(build_retriever())
    messages, trace_id = ask(agent, question, "test-tracing", USER_ID)
    assert "25" in messages[-1].text

    observations = _read_trace(trace_id)
    by_type = {}
    for observation in observations:
        by_type.setdefault(observation.type.upper(), []).append(observation)

    assert [o.name for o in by_type["AGENT"] if o.parent_observation_id is None] == [
        "library_agent"
    ]
    assert [o.name for o in by_type["TOOL"]] == ["search_library"]
    assert "Membership" in str(by_type["RETRIEVER"][0].output)
    # Qwen runs twice: once to choose the tool call, once to write the answer.
    assert len(by_type["GENERATION"]) == 2
    for generation in by_type["GENERATION"]:
        assert generation.model == "qwen3.5:latest"
        assert generation.usage_details["input"] > 0
        assert generation.usage_details["output"] > 0


def _read_trace(trace_id: str) -> list:
    # Langfuse ingests asynchronously: after flush(), its worker writes the
    # observations to ClickHouse a few seconds later. Poll until both Qwen calls
    # and the tool call are readable, or fail after 60 seconds.
    langfuse = get_client()
    langfuse.flush()
    deadline = time.monotonic() + 60
    while True:
        observations = langfuse.api.observations.get_many(
            trace_id=trace_id, fields="core,basic,io,model,usage"
        ).data
        types = [o.type.upper() for o in observations]
        if types.count("GENERATION") >= 2 and "TOOL" in types and "RETRIEVER" in types:
            return observations
        assert time.monotonic() < deadline, f"trace {trace_id} incomplete: {types}"
        time.sleep(2)
