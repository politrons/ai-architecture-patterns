"""Optimize a library question classifier using a local Ollama model."""

import dspy
from dspy.evaluate import answer_exact_match

from examples import TRAIN, VALIDATION


# DSPy uses this signature's docstring as the initial instruction to Qwen.
class ClassifyQuestion(dspy.Signature):
    """Classify a library question."""

    # InputField marks the text we supply, e.g. "When does the library open?"
    question: str = dspy.InputField()
    # OutputField names the prediction. The description suggests labels to Qwen.
    answer: str = dspy.OutputField(
        desc="One of: opening_hours, membership, book_loans, unknown"
    )


def _optimize_classifier() -> dspy.Predict:
    """Compare prompts once at startup and return the selected classifier."""
    # Create a model client. The openai/ prefix selects Ollama's compatible API.
    lm = dspy.LM(
        "openai/qwen3.5:latest",
        api_base="http://127.0.0.1:11434/v1",  # Send requests to local Ollama.
        api_key="ollama",  # The local endpoint accepts a placeholder key.
        reasoning_effort="none",  # Ask Qwen to skip extended reasoning.
        temperature=0,  # Reduce variation between classifications.
    )
    # Use this client by default for both classification and prompt optimization.
    dspy.configure(lm=lm)

    # Build the original classifier. No prediction runs until we call it.
    baseline = dspy.Predict(ClassifyQuestion)

    # Search only over instructions so the two prompts are easy to compare.
    optimizer = dspy.MIPROv2(
        metric=answer_exact_match,  # Rank candidates by the same label metric.
        auto="light",  # Use DSPy's smallest automatic search budget.
        max_bootstrapped_demos=0,  # Keep generated examples out of the final prompt.
        max_labeled_demos=0,  # Keep training examples out of the final prompt.
        num_threads=1,  # Evaluate one question at a time on local Ollama.
    )
    # Propose instructions using TRAIN and select the best on VALIDATION.
    return optimizer.compile(baseline, trainset=TRAIN, valset=VALIDATION)


def main() -> None:
    print("Optimizing the classifier...")
    classifier = _optimize_classifier()
    print("\nAsk a library question. Press Enter to exit.")
    while question := input("Ask a question: ").strip():
        # Reuse the selected instructions for every question in this session.
        prediction = classifier(question=question)
        print(f"Category: {prediction.answer}")


if __name__ == "__main__":
    main()
