# Agentic RAG with Docling, LangChain and Ollama

Each example contains its own agent, handbook, entry point and tests. All three use Qwen through Ollama. The in-memory example uses multilingual embeddings so you can ask questions in Spanish about the English handbook.

| Example | What changes | Try asking |
| --- | --- | --- |
| [01 · In memory](normal/README.md) | LangChain computes cosine similarity in RAM. | How much does it cost to become a member? |
| [02 · Persistent](persisted/README.md) | Each launch rebuilds the demo table and searches its vectors with pgvector. | How long can I keep a book? |
| [03 · Hybrid](hybrid/README.md) | Elasticsearch searches vectors and keywords. LangChain merges the rankings. | What does REF-2026-042 specify? |

## Set up once

Run these commands from the **repository root** with Ollama running. The persistent and hybrid examples also use Docker Compose.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull nomic-embed-text
ollama pull nomic-embed-text-v2-moe
ollama pull qwen3.5:latest
```

Run the commands in the example's own directory with the root interpreter. Start with the [in-memory agent](normal/src/in_memory_rag_agent.py), [PostgreSQL agent](persisted/src/postgres_rag_agent.py) or [hybrid agent](hybrid/src/hybrid_rag_agent.py).

## Follow one question

1. **Index the handbook.** `DoclingLoader` reads the local Markdown file. Docling's `HierarchicalChunker` follows the document structure, yielding six LangChain documents for this handbook. `OllamaEmbeddings` uses `nomic-embed-text-v2-moe` in memory and `nomic-embed-text` for PostgreSQL and Elasticsearch.
2. **Ask the agent.** `create_agent` gives Qwen a tool named `search_library`. For “How long can I keep a book?”, Qwen chooses the search query.
3. **Retrieve evidence.** `create_retriever_tool` passes the query to the selected retriever. The tool returns the passages to Qwen and keeps the original documents in `ToolMessage.artifact` for tests.
4. **Answer.** Qwen reads “Members can borrow books for 14 days” and cites *Book loans*. The terminal shows the tool call, passages and answer using LangChain's `pretty_print()`.

The agent chooses whether to call the tool. The prompt requests a search on every question. Look for `search_library` in the trace to verify that it happened. Try “Does the library have a swimming pool?” to see how Qwen handles missing evidence.

## Verify all three

Each example indexes the handbook before asking a question. Before testing, run [postgres.py](persisted/src/postgres.py) and [elastic.py](hybrid/src/elastic.py) from their respective example directories to populate both stores.

Docling may warn that the external `langchain_docling` plugin is disabled. That plugin describes images. The Markdown loader works without it.

Leave both services running and run these checks from `patterns/rag`.

```bash
../../.venv/bin/python -m pytest -q
../../.venv/bin/ruff check .
```

The tests use real models and stores. They check the tool messages and returned documents as well as facts in the answer. Model output can vary.
