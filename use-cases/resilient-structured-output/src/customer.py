"""Model fallback with LiteLLM and structured output with Pydantic AI."""

import asyncio
from pathlib import Path

import httpx
from dotenv import dotenv_values
from pydantic import BaseModel, Field
from pydantic_ai import Agent, UnexpectedModelBehavior
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.litellm import LiteLLMProvider

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Customer(BaseModel):
    """Both the primary and the fallback must satisfy this contract."""

    name: str = Field(min_length=1)
    age: int = Field(ge=0, le=120)
    city: str = Field(min_length=1)


customer_agent = Agent(
    instructions="Extract the customer's name, age and city. Never invent or change a value.",
    output_type=Customer,
    # Invalid fields trigger a correction through the same alias, up to three times.
    retries=3,
)


async def extract_customer(description: str) -> Customer:
    async with httpx.AsyncClient(event_hooks={"response": [_show_fallback]}) as client:
        provider = LiteLLMProvider(
            api_base="http://127.0.0.1:4107/v1",
            api_key=dotenv_values(ENV_FILE)["LITELLM_MASTER_KEY"],
            http_client=client,
        )
        # LiteLLM resolves the alias and selects the fallback defined in config.yaml.
        model = OpenAIChatModel("customer-extractor", provider=provider)
        result = await customer_agent.run(description, model=model)
        return result.output


async def _show_fallback(response: httpx.Response) -> None:
    # The proxy headers show which model actually handled this request.
    print("Serving model:", response.headers.get("x-litellm-model-name"))
    print("Fallback attempts:", response.headers.get("x-litellm-attempted-fallbacks"))


def main() -> None:
    description = input("Describe a customer: ")
    try:
        customer = asyncio.run(extract_customer(description))
    except UnexpectedModelBehavior as error:
        raise SystemExit(f"Could not extract a valid customer: {error}") from error

    print(customer.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
