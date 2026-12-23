"""Ask the same agent about book loans at two library branches."""

from dataclasses import dataclass

from pydantic_ai import Agent, RunContext
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider

BOOK_LOAN_POLICY_TOOL_NAME = "book_loan_policy"


@dataclass
class LibraryService:
    branch: str
    loan_days: int

    def loan_policy(self) -> str:
        return f"{self.branch} Library lends books for {self.loan_days} days."


library_agent = Agent(
    OllamaModel(
        "qwen3.5:latest",
        provider=OllamaProvider(base_url="http://127.0.0.1:11434/v1"),
    ),
    model_settings={"temperature": 0, "thinking": False},
    # deps_type declares the expected type. Each run supplies its own instance.
    deps_type=LibraryService,
    instructions=(
        f"Call {BOOK_LOAN_POLICY_TOOL_NAME} and answer with the branch name and loan period."
    ),
)


# Qwen requests the tool. Pydantic AI supplies ctx with this run's service.
@library_agent.tool(
    name=BOOK_LOAN_POLICY_TOOL_NAME, description="Look up the book loan period."
)
def _book_loan_policy(ctx: RunContext[LibraryService]) -> str:
    return ctx.deps.loan_policy()


def main() -> None:
    question = "How long can I borrow a book?"
    print(question)
    for library in (LibraryService("Central", 14), LibraryService("Riverside", 21)):
        result = library_agent.run_sync(question, deps=library)
        print(result.output)


if __name__ == "__main__":
    main()
