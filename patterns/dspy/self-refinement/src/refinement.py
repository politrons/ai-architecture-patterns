"""Refine a short library notice with DSPy and local Qwen."""

import dspy


class LibraryNotice(dspy.Signature):
    loan_period: str = dspy.InputField()
    notice: str = dspy.OutputField()


def score_notice(inputs: dict, prediction: dspy.Prediction) -> float:
    """A notice must include the exact loan period and fit in eight words."""
    notice = prediction.notice
    score = 0.0
    if inputs["loan_period"] in notice:
        score += 0.5
    if len(notice.split()) <= 8:
        score += 0.5
    print(f"Score {score}/1.0 | {notice}")
    return score


def main() -> None:
    # The OpenAI-compatible endpoint runs on local Ollama.
    lm = dspy.LM(
        "openai/qwen3.5:latest",
        api_base="http://127.0.0.1:11434/v1",
        api_key="ollama",
        reasoning_effort="none",
    )
    dspy.configure(lm=lm)

    notice_generator = dspy.Predict(
        LibraryNotice.with_instructions(
            "Write a friendly reminder about the library's book loan period."
        )
    )

    # One refine() call runs this loop inside DSPy:
    # 1. notice_generator asks Qwen to write a draft.
    # 2. Python runs score_notice. A score >= threshold ends the loop.
    # 3. If attempts remain, DSPy sends Qwen the draft, score, target and score_notice source.
    # 4. Qwen suggests a fix, such as keeping "14 days" within eight words.
    # 5. DSPy retries step 1 with that advice in hint_ and keeps the best draft.
    refine = dspy.Refine(
        module=notice_generator,
        reward_fn=score_notice,
        threshold=1.0,  # Both 0.5-point checks must pass to stop early.
        N=3,  # At most three drafts, including the first.
    )
    result = refine(loan_period="14 days")
    print(f"Selected notice: {result.notice}")


if __name__ == "__main__":
    main()
