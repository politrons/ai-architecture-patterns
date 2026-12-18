"""Check the scoring rule and the real DSPy refinement loop."""

import dspy
import pytest

from refinement import main, score_notice


@pytest.mark.parametrize(
    ("notice", "expected"),
    [
        ("Please return books within 14 days.", 1.0),
        ("Please return all your library books within 14 days.", 0.5),
        ("Please return books tomorrow.", 0.5),
        ("Please return all your library books by next Friday.", 0.0),
    ],
)
def test_notice_score(notice, expected):
    prediction = dspy.Prediction(notice=notice)
    assert score_notice({"loan_period": "14 days"}, prediction) == expected


def test_refine_selects_the_best_attempt_with_ollama(capsys):
    main()
    output = capsys.readouterr().out
    attempts = [line for line in output.splitlines() if line.startswith("Score ")]
    assert 1 <= len(attempts) <= 3
    assert all("1.0/1.0" not in line for line in attempts[:-1])
    best = max(attempts, key=lambda line: float(line.split()[1].split("/")[0]))
    assert output.rstrip().endswith("Selected notice: " + best.split(" | ")[1])
