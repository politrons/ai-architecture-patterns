# Observe a LangChain agent with Langfuse

[One library agent](langfuse/README.md) records a trace per question, groups traces by session and user, and accepts optional feedback on each answer.

## Follow one question

In [library_rag_agent.py](langfuse/src/library_rag_agent.py), attach the Langfuse callback to the existing agent invocation.

```python
from langfuse.langchain import CallbackHandler

handler = CallbackHandler()
result = agent.invoke(
    {"messages": [("user", question)]},
    config={
        "callbacks": [handler],
        "run_name": "library_agent",
        "metadata": {
            "langfuse_session_id": session_id,
            "langfuse_user_id": user_id,
        },
    },
)
```

```text
              User Question
                   │
                   ▼
             LangChain Agent
                   │
             CallbackHandler ──────────► Langfuse
                   │                         │
                   ▼                         ▼
             Qwen (LLM)                  Generation
                   │                     Tokens
                   ▼                     Latency
             search_library                  │
                   │                         ▼
                   ▼                    Tool execution
               Retriever                     │
                   │                         ▼
                   ▼                    Documents
             Qwen (LLM)                      │
                   │                         ▼
                   ▼                    Generation
             Final Answer
```

LangChain calls the handler as each step starts and ends. The first Qwen call selects the tool. The second uses the retrieved passages to answer. Langfuse groups those observations under one trace. The query embedding contributes to retriever latency.

The callback reads the session and user IDs from LangChain metadata. Each question keeps its own trace ID for feedback.

## Set up once

Run these commands from the **repository root** with Ollama running.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull nomic-embed-text
ollama pull qwen3.5:latest
```

## Connect to Langfuse

From `patterns/observability`, use an existing Langfuse project. Export these three variables or set them in a local `.env` file. Use the base URL and key pair for the same project.

```dotenv
LANGFUSE_BASE_URL=https://your-langfuse-host
LANGFUSE_PUBLIC_KEY=<project-public-key>
LANGFUSE_SECRET_KEY=<project-secret-key>
```

The agent sends the question, retrieved text and answer to that project. Keep the keys out of Git. If you need a local project, follow the [optional Docker setup](infrastructure/README.md).

## Run

From `patterns/observability`, run the agent and ask **How much does it cost to become a member?**

```bash
../../.venv/bin/python langfuse/src/main.py
```

Rate the answer with `y` or `n`, or press Enter to skip. Ask another question, then press Enter at the question prompt to finish. Open a trace link or find the session ID under **Sessions**. The SDK exports in batches. `get_client().flush()` sends pending data before the CLI exits.

## Verify traces and feedback

With Ollama and Langfuse running, run these checks from `patterns/observability`.

```bash
../../.venv/bin/python -m pytest -q
../../.venv/bin/ruff check .
```

The tests ask Qwen real questions and read the traces and scores back from the Langfuse API. They wait up to 60 seconds for the worker to ingest them.
