"""Check which branch the real tool reads on each run."""

import json

from pydantic_ai.models.test import TestModel as ModelDouble

from library_agent import BOOK_LOAN_POLICY_TOOL_NAME, LibraryService, library_agent


def test_each_run_uses_its_own_library():
    # Test double: call the registered tool and report its result as JSON.
    model = ModelDouble()
    question = "How long can I borrow a book?"
    central = library_agent.run_sync(
        question, deps=LibraryService("Central", 14), model=model
    )
    riverside = library_agent.run_sync(
        question, deps=LibraryService("Riverside", 21), model=model
    )

    assert (
        json.loads(central.output)[BOOK_LOAN_POLICY_TOOL_NAME]
        == "Central Library lends books for 14 days."
    )
    assert (
        json.loads(riverside.output)[BOOK_LOAN_POLICY_TOOL_NAME]
        == "Riverside Library lends books for 21 days."
    )
