# Langfuse

Three independent library examples share one Langfuse project and the repository's Python environment.

| Example | What to try | Integration |
| --- | --- | --- |
| [Observability](observability/) | Inspect a tool call, group questions by session and rate an answer. | LangChain callback → Langfuse |
| [Prompt management](prompt-management/) | Change the answer language and roll back while the CLI stays open. | Langfuse prompt → Ollama |
| [Evaluation](evaluation/) | Run three library questions and inspect exact-match scores. | Langfuse dataset → Qwen → evaluator |

## Set up once

Start Ollama. From the repository root, install the shared dependencies if needed and pull Qwen.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull qwen3.5:latest
```

Only the observability agent needs embeddings. For that example, also run `ollama pull nomic-embed-text`.

## Connect to Langfuse

For a local project, follow the [Docker Compose setup](infrastructure/README.md). All three examples use `patterns/langfuse/.env`. The Compose project name stays the same so existing local volumes remain available.

For an existing project, export the following variables or set them in that file. Keep the keys out of Git.

```dotenv
LANGFUSE_BASE_URL=https://your-langfuse-host
LANGFUSE_PUBLIC_KEY=<project-public-key>
LANGFUSE_SECRET_KEY=<project-secret-key>
```

Use a demo project. Observability sends questions, retrieved passages and answers to Langfuse. Prompt management creates two versions of `library-assistant` if that prompt does not exist. Evaluation stores the `library-questions` dataset and a scored run for each execution.

## Run

From `patterns/langfuse`, choose one command. The first two examples are interactive. Evaluation runs once and prints a report.

```bash
../../.venv/bin/python observability/src/main.py
../../.venv/bin/python prompt-management/src/library_prompts.py
../../.venv/bin/python evaluation/src/library_evaluation.py
```

## Verify

With Langfuse and Ollama running, run the tests from `patterns/langfuse`.

```bash
../../.venv/bin/python -m pytest -q
../../.venv/bin/ruff check .
```
