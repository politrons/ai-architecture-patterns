"""Exercise the agent's real validation and retry loop without starting Ollama."""

import pytest
from pydantic_ai import UnexpectedModelBehavior
from pydantic_ai.messages import ModelResponse, RetryPromptPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import RunUsage

from main import Customer, customer_agent

DESCRIPTION = "John Smith is 35 years old and lives in London."


def test_invalid_age_triggers_a_correction():
    # Test double: Qwen returns a bad age, then fixes it after validation feedback.
    def reply(messages, info):
        retry = isinstance(messages[-1].parts[-1], RetryPromptPart)
        return _customer_response(info, age=35 if retry else 250)

    result = customer_agent.run_sync(DESCRIPTION, model=FunctionModel(reply))
    assert result.output == Customer(name="John Smith", age=35, city="London")
    assert result.usage.requests == 2


def test_stops_after_three_retries():
    # Test double: every model reply violates the age constraint.
    def reply(messages, info):
        return _customer_response(info, age=250)

    usage = RunUsage()
    with pytest.raises(UnexpectedModelBehavior):
        customer_agent.run_sync(DESCRIPTION, model=FunctionModel(reply), usage=usage)
    assert usage.requests == 4


def _customer_response(info, age: int) -> ModelResponse:
    data = {"name": "John Smith", "age": age, "city": "London"}
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, data)])
