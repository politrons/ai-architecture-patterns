"""Let Qwen choose a library tool and supply its typed arguments."""

from typing import Literal

from pydantic import PositiveInt
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider

library_agent = Agent(
    OllamaModel(
        "qwen3.5:latest",
        provider=OllamaProvider(base_url="http://127.0.0.1:11434/v1"),
    ),
    model_settings={"temperature": 0, "thinking": False},
    instructions=(
        "Use the available tools to answer library questions briefly. "
        "Ask for missing details instead of guessing."
    ),
)


# tool_plain exposes the function without a RunContext. Pydantic AI derives
# the argument schema from the annotations and validates each call before execution.
@library_agent.tool_plain(
    name="get_opening_hours", description="Look up library hours for a day of the week."
)
def _get_opening_hours(
    day: Literal[
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
    ],
) -> str:
    return "Closed" if day in ("Saturday", "Sunday") else "9 AM to 5 PM"


@library_agent.tool_plain(
    name="get_membership_fee",
    description="Calculate the total membership fee in euros.",
)
def _get_membership_fee(years: PositiveInt) -> str:
    return f"{25 * years} euros"


@library_agent.tool_plain(
    name="get_loan_period",
    description="Look up the book loan period for a library branch.",
)
def _get_loan_period(branch: Literal["Central", "Riverside"]) -> str:
    return "14 days" if branch == "Central" else "21 days"


def main() -> None:
    question = input("Ask the library: ")
    result = library_agent.run_sync(question)

    # Show the calls Qwen requested before printing its final answer.
    for message in result.new_messages():
        if isinstance(message, ModelResponse):
            for call in message.tool_calls:
                print("Tool request:", call.tool_name, call.args_as_dict())
    print(result.output)


if __name__ == "__main__":
    main()
