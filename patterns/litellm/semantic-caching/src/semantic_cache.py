"""Ask three questions through LiteLLM's semantic cache."""

from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
QUESTIONS = (
    "What is the capital of France?",
    "Can you tell me the capital of France?",
    "What is the capital of Japan?",
)


def ask(question: str, namespace: str) -> httpx.Response:
    api_key = dotenv_values(ENV_FILE)["LITELLM_MASTER_KEY"]
    response = httpx.post(
        "http://127.0.0.1:4106/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "assistant",
            "messages": [{"role": "user", "content": question}],
            "temperature": 0,
            "cache": {"namespace": namespace},
        },
        timeout=120,
    )
    response.raise_for_status()
    return response


def main() -> None:
    # Each run starts with an empty cache namespace shared by the three questions.
    namespace = uuid4().hex
    for question in QUESTIONS:
        response = ask(question, namespace)
        # LiteLLM returns a cache key when it reuses a stored response.
        status = "MISS"
        if "x-litellm-cache-key" in response.headers:
            similarity = float(response.headers["x-litellm-semantic-similarity"])
            status = f"HIT ({similarity:.3f})"
        answer = response.json()["choices"][0]["message"]["content"]
        print(f"{status} | {question} | {answer}")


if __name__ == "__main__":
    main()
