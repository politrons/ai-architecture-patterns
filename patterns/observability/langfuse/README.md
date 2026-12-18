# Langfuse tracing, sessions and user feedback

[main.py](src/main.py) builds one [LangChain agent](src/library_rag_agent.py) per session. It searches the [handbook](documents/library.md) with Ollama and records one trace per question. The session groups traces for review. Each question still starts with an empty message history.

## Run

[Configure Langfuse and Ollama](../README.md#set-up-once), then run this command from `patterns/observability/langfuse`.

```bash
../../../.venv/bin/python src/main.py
```

1. Ask **How much does it cost to become a member?** Look for *Membership* and **25 euros**. Enter `y` to rate the answer as helpful.
2. Ask **Does the library have a swimming pool?** Enter `n` to try a negative rating, or press Enter to skip.
3. Press Enter at the next question prompt to finish. Find the printed ID under **Sessions**.

## Inspect one trace

Open the first trace link. The [callback](../README.md#follow-one-question) records Qwen choosing the tool, the two passages returned by the retriever and Qwen generating the answer. Inspect either generation for token counts and latency.

```text
library_agent                agent        one per question; run_name sets the name
├─ model                     chain        LangGraph node
│  └─ ChatOllama             generation   qwen3.5:latest · input and output tokens · latency
├─ tools                     chain        LangGraph node
│  └─ search_library         tool         query in, passages out
│     └─ VectorStoreRetriever retriever   the two closest sections, Membership first
└─ model                     chain
   └─ ChatOllama             generation   “25 euros per year” · tokens · latency
```

![How LangChain callbacks produce one Langfuse trace](docs/trace.svg)

## Compare the two answers

Both traces share `langfuse_session_id` and `langfuse_user_id`. Each call to `ask()` returns its own `handler.last_trace_id`. The CLI uses it for the trace link and for `create_score()`, which attaches a boolean `helpful` rating to that answer. Skipping a rating leaves it unset.

![Two traces in a session with separate user ratings](docs/architecture-flow.svg)

## Test

```bash
../../../.venv/bin/python -m pytest -q
```
