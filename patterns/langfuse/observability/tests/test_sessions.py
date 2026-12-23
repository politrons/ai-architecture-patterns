"""Ask two real questions in one session and read the session and scores back."""

import time
from uuid import uuid4

from langfuse import get_client

from library_rag_agent import ask, build_agent, record_feedback
from main import USER_ID, build_retriever

FEE = "How much does it cost to become a member?"
POOL = "Does the library have a swimming pool?"


def test_two_questions_share_a_session_and_carry_scores():
    agent = build_agent(build_retriever())
    session_id = f"test-{uuid4().hex[:8]}"

    _, fee_trace = ask(agent, FEE, session_id, USER_ID)
    _, pool_trace = ask(agent, POOL, session_id, USER_ID)
    record_feedback(fee_trace, helpful=True)
    record_feedback(pool_trace, helpful=False)
    get_client().flush()

    assert fee_trace != pool_trace
    for trace_id, rating in [(fee_trace, 1.0), (pool_trace, 0.0)]:
        root = _read_root(trace_id)
        assert root.session_id == session_id
        assert root.user_id == USER_ID
        assert _read_scores(trace_id) == {"helpful": rating}


def _read_root(trace_id: str):
    def read():
        return get_client().api.observations.get_many(
            trace_id=trace_id, is_root_observation=True, fields="core,basic"
        )

    return _poll(read)[0]


def _read_scores(trace_id: str) -> dict[str, float]:
    def read():
        return get_client().api.scores_v3.get_many_v3(trace_id=trace_id)

    return {score.name: score.value for score in _poll(read)}


def _poll(read) -> list:
    # Langfuse ingests asynchronously: after flush(), its worker writes observations
    # and scores to ClickHouse a few seconds later. Poll for up to 60 seconds.
    deadline = time.monotonic() + 60
    while not (data := read().data):
        assert time.monotonic() < deadline, f"not ingested after 60 seconds: {data}"
        time.sleep(2)
    return data
