"""Translate one Spanish sentence through the local LiteLLM gateway."""

from pathlib import Path

import httpx
from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def translate(text: str) -> httpx.Response:
    api_key = dotenv_values(ENV_FILE)["LITELLM_MASTER_KEY"]
    # LiteLLM resolves the translator alias using config.yaml.
    return httpx.post(
        "http://127.0.0.1:4102/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "translator",
            "messages": [
                {
                    "role": "system",
                    "content": "Translate into English. Return only the translation.",
                },
                {"role": "user", "content": text},
            ],
            "temperature": 0,
        },
        timeout=120,
    )


def main() -> None:
    response = translate("Buenos días, ¿cómo estás?")
    response.raise_for_status()
    # The gateway header identifies the actual Ollama model behind the alias.
    print("Model:", response.headers["x-litellm-model-name"])
    print("Fallback attempts:", response.headers["x-litellm-attempted-fallbacks"])
    print("Translation:", response.json()["choices"][0]["message"]["content"])


if __name__ == "__main__":
    main()
