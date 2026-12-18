"""Use the real local retriever and models to check both sides of the rubric."""

from judge import GENERATOR_LM, JUDGE_LM, answer_generator, build_retriever, judge

QUESTION = "How long can I keep a book?"


def test_judge_accepts_the_supported_answer():
    retrieved_context = build_retriever()(QUESTION).passages
    assert any("14 days" in line for line in retrieved_context)
    prediction = answer_generator(
        question=QUESTION, retrieved_context=retrieved_context, lm=GENERATOR_LM
    )
    assert "14 days" in prediction.answer
    verdict = judge(
        question=QUESTION,
        retrieved_context=retrieved_context,
        answer=prediction.answer,
        lm=JUDGE_LM,
    )
    assert verdict.relevant and verdict.accurate and verdict.grounded


def test_judge_rejects_the_wrong_loan_period():
    # The 30-day deadline applies to replacing lost books, not borrowing them.
    verdict = judge(
        question=QUESTION,
        retrieved_context=build_retriever()(QUESTION).passages,
        answer="You can borrow a book for 30 days.",
        lm=JUDGE_LM,
    )
    assert verdict.relevant
    assert not verdict.accurate
    assert not verdict.grounded
    assert "14" in verdict.explanation
