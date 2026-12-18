"""Send the same translation request with two different routing tags."""

from pathlib import Path

import httpx
from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def translate(text: str, tier: str) -> httpx.Response:
    api_key = dotenv_values(ENV_FILE)["LITELLM_MASTER_KEY"]
    # Only the tag changes. LiteLLM selects a deployment under the translator alias.
    return httpx.post(
        "http://127.0.0.1:4104/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "x-litellm-tags": tier},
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
    for tier in ("standard", "premium"):
        response = translate("Buenos días, ¿cómo estás?", tier)
        response.raise_for_status()
        # The response header reveals which model served the request.
        model = response.headers["x-litellm-model-name"]
        translation = response.json()["choices"][0]["message"]["content"]
        print(f"{tier} | {model} | {translation}")


if __name__ == "__main__":
    main()
