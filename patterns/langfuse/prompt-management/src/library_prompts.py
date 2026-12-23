"""Change the library assistant's instructions in Langfuse while the CLI runs."""

from pathlib import Path

import ollama
from dotenv import load_dotenv
from langfuse import get_client

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
langfuse = get_client()
PROMPT_NAME = "library-assistant"


def ask(question: str) -> tuple[int, str]:
    # Fetch the current production version on every question, bypassing the SDK cache.
    prompt = langfuse.get_prompt(PROMPT_NAME, label="production", cache_ttl_seconds=0)
    response = ollama.chat(
        model="qwen3.5:latest",
        messages=[
            # compile replaces {{branch}} in the template stored in Langfuse.
            {"role": "system", "content": prompt.compile(branch="Central")},
            {"role": "user", "content": question},
        ],
        think=False,
        options={"temperature": 0},
    )
    return prompt.version, response.message.content


def _create_demo_prompts() -> None:
    # Only seed a new prompt. Restarting the CLI must preserve edits and labels.
    if langfuse.api.prompts.list(name=PROMPT_NAME).data:
        return

    template = (
        "You are the {{branch}} Library assistant. Book loans last 14 days. "
        "Annual membership costs 25 euros. Use only these facts. "
    )
    langfuse.create_prompt(
        name=PROMPT_NAME,
        prompt=template + "Answer in one short sentence in English.",
        labels=["production"],
    )
    langfuse.create_prompt(
        name=PROMPT_NAME,
        prompt=template + "Answer in one short sentence in Spanish.",
        labels=["staging"],
    )


def main() -> None:
    _create_demo_prompts()
    while question := input("Ask the library (Enter to exit): ").strip():
        version, answer = ask(question)
        print(f"{PROMPT_NAME} v{version} [production] | {answer}")


if __name__ == "__main__":
    main()
