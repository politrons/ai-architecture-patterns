"""Extract a typed customer from one sentence with local Qwen."""

from pydantic import BaseModel, Field
from pydantic_ai import Agent, UnexpectedModelBehavior
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider


class Customer(BaseModel):
    """Pydantic validates field types and constraints such as minimum length and age limits."""

    name: str = Field(min_length=1)
    age: int = Field(ge=0, le=120)
    city: str = Field(min_length=1)


customer_agent = Agent(
    OllamaModel(
        "qwen3.5:latest",
        provider=OllamaProvider(base_url="http://127.0.0.1:11434/v1"),
    ),
    model_settings={"temperature": 0, "thinking": False},
    instructions="Extract the customer's name, age and city. Never invent or change a value.",
    # Pydantic AI derives the output schema from Customer and validates each reply.
    output_type=Customer,
    # A validation error goes back to Qwen for up to three corrections.
    retries=3,
)


def main() -> None:
    description = input("Describe a customer: ")
    try:
        result = customer_agent.run_sync(description)
    except UnexpectedModelBehavior as error:
        print(f"Could not extract a valid customer: {error}")
        return

    # The output is already a Customer. JSON is only for display.
    print(result.output.model_dump_json(indent=2))
    print(f"Model requests: {result.usage.requests}")


if __name__ == "__main__":
    main()
