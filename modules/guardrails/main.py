"""Minimal LangChain + NeMo Guardrails demo, backed by local Ollama."""

import os
import sys
from pathlib import Path

# Use NeMo's native Ollama adapter for rail checks, even if the shell opts into LangChain.
os.environ["NEMOGUARDRAILS_LLM_FRAMEWORK"] = "default"

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from nemoguardrails import RailsConfig
from nemoguardrails.integrations.langchain.runnable_rails import RunnableRails


MODEL = "llama3.1:8b"
CONFIG_DIR = Path(__file__).resolve().parent / "config"


def build_chain() -> RunnableRails:
    prompt: ChatPromptTemplate = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You answer questions about the demo library's hours only. "
                "It is open Monday to Friday, 09:00-17:00, and closed "
                "Saturday and Sunday. Answer briefly using only these facts.",
            ),
            ("human", "{input}"),
        ]
    )
    langchain_chain = prompt | ChatOllama(model=MODEL, temperature=0) | StrOutputParser()
    rail_config = RailsConfig.from_path(str(CONFIG_DIR))
    return RunnableRails(rail_config, runnable=langchain_chain)


def main() -> int:
    if len(sys.argv) < 2:
        print('Usage: python main.py "When is the library open?"', file=sys.stderr)
        return 2

    question = " ".join(sys.argv[1:])
    result = build_chain().invoke({"input": question})
    answer = result["output"] if isinstance(result, dict) else result
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
