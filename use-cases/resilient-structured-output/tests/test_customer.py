"""Verify the live fallback and the output contract separately."""

from socket import create_connection

import pytest
from pydantic_ai import UnexpectedModelBehavior
from pydantic_ai.models.test import TestModel as ModelDouble
from pydantic_ai.usage import RunUsage

from customer import ENV_FILE, Customer, customer_agent, extract_customer

DESCRIPTION = "My name is John Smith, I am 35 years old and I live in London."


@pytest.mark.asyncio
async def test_missing_primary_returns_valid_customer_from_qwen(capsys):
    if not ENV_FILE.exists():
        pytest.skip("Start ./gateway.sh first")
    try:
        create_connection(("127.0.0.1", 4107), timeout=1).close()
    except ConnectionRefusedError:
        pytest.skip("Start ./gateway.sh first")

    customer = await extract_customer(DESCRIPTION)
    assert customer == Customer(name="John Smith", age=35, city="London")
    output = capsys.readouterr().out
    assert "Serving model: ollama_chat/qwen3.5:latest" in output
    assert "Fallback attempts: 1" in output


@pytest.mark.parametrize("age", [-1, 250])
def test_invalid_output_never_becomes_a_customer(age):
    # Test double: every model response violates the age constraint.
    model = ModelDouble(
        custom_output_args={"name": "John Smith", "age": age, "city": "London"}
    )
    usage = RunUsage()
    with pytest.raises(UnexpectedModelBehavior):
        customer_agent.run_sync(DESCRIPTION, model=model, usage=usage)
    assert usage.requests == 4
