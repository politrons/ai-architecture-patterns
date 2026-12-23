"""Check tool argument validation and correction without running Ollama."""

import pytest
from pydantic_ai.messages import (
    ModelResponse,
    RetryPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import FunctionModel

from library_tools import library_agent


@pytest.mark.parametrize(
    ("tool", "argument", "invalid", "valid", "expected"),
    [
        ("get_opening_hours", "day", "Funday", "Tuesday", "9 AM to 5 PM"),
        ("get_opening_hours", "day", "Weekend", "Sunday", "Closed"),
        ("get_membership_fee", "years", 0, 2, "50 euros"),
        ("get_loan_period", "branch", "Unknown", "Central", "14 days"),
        ("get_loan_period", "branch", "Unknown", "Riverside", "21 days"),
    ],
)
def test_invalid_arguments_trigger_feedback_before_tool_execution(
    tool, argument, invalid, valid, expected
):
    # Test double: ask for an invalid call, then correct it on validation feedback.
    def reply(messages, info):
        part = messages[-1].parts[-1]
        if isinstance(part, ToolReturnPart):
            return ModelResponse(parts=[TextPart(part.content)])
        value = valid if isinstance(part, RetryPromptPart) else invalid
        return ModelResponse(parts=[ToolCallPart(tool, {argument: value})])

    result = library_agent.run_sync(
        "Check the library policy.", model=FunctionModel(reply)
    )
    assert result.output == expected
    assert result.usage.requests == 3
