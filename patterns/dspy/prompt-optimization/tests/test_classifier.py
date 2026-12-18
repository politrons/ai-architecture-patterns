"""Check the real DSPy examples and run the local optimizer."""

import dspy
from dspy.evaluate import answer_exact_match

from examples import TEST, TRAIN, VALIDATION
from main import ClassifyQuestion, _optimize_classifier, main


def test_questions_are_separate_and_cover_all_labels():
    questions = [item.question for item in TRAIN + VALIDATION + TEST]
    assert len(questions) == len(set(questions))
    for split in (TRAIN, VALIDATION, TEST):
        assert {item.answer for item in split} == {
            "opening_hours",
            "membership",
            "book_loans",
            "unknown",
        }
        assert all(list(item.inputs().keys()) == ["question"] for item in split)


def test_optimize_once_and_classify_questions_with_ollama(capsys, monkeypatch):
    # Test double for terminal input only. DSPy and Ollama run normally.
    questions = iter(["What time do you open?", "How do I join the library?", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(questions))
    main()
    output = capsys.readouterr().out
    assert output.count("Optimizing the classifier...") == 1
    assert "Test accuracy:" not in output
    assert output.splitlines()[-2:] == [
        "Category: opening_hours",
        "Category: membership",
    ]


def test_held_out_accuracy_with_ollama():
    classifier = _optimize_classifier()
    evaluate = dspy.Evaluate(devset=TEST, metric=answer_exact_match, num_threads=1)
    before = evaluate(dspy.Predict(ClassifyQuestion))
    after = evaluate(classifier)
    print(f"Test accuracy: {before.score}% -> {after.score}%")
    assert len(before.results) == len(after.results) == len(TEST)
    assert after.score > 0
