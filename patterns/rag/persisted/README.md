# 02 · Persistent RAG with PostgreSQL and pgvector

Run [postgres.py](src/postgres.py) to index the [local handbook](documents/library.md) in PostgreSQL and ask the [RAG agent](src/postgres_rag_agent.py) one question.

`DoclingLoader` reads Markdown and `HierarchicalChunker` splits it by document structure. For this handbook, each policy produces one LangChain `Document`. The heading appears in the text and in `metadata["dl_meta"]["headings"]`.

`create_retriever_tool` exposes the retriever as `search_library` to Qwen. Look for the tool call, retrieved passages and final answer in the terminal.

![PostgreSQL agent and retrieval flow](docs/architecture-flow.svg)

## Embeddings and vector search with nomic-embed-text and pgvector

`main()` connects through `PGEngine` and creates the table. `store.add_documents()` embeds the six passages and saves them before the question prompt appears. The agent then searches the same `PGVectorStore` using a new vector for the query.

```text
    1. INDEX AT STARTUP                 2. ASK AND RETRIEVE

         library.md                       User question
             │                                  │
             ▼                                  ▼
       DoclingLoader                      Qwen 3.5 agent
             │                                  │
             ▼                                  ▼
    HierarchicalChunker                 search_library tool
             │                                  │
             ▼                                  ▼
    6 LangChain documents               PGVectorStore retriever
             │                                  │
             ▼                                  ▼
      nomic-embed-text                   nomic-embed-text
      6 passage vectors                   1 query vector
      768 values each                       768 values
             │                                  │
             ▼                                  ▼
     PostgreSQL table ────────────────► pgvector search
     library_sections                   by cosine distance
     Text, metadata and vectors                 │
                                                ▼
                                         Top 2 passages
                                                │
                                                ▼
                                          Qwen 3.5 agent
                                                │
                                                ▼
                                           Final answer
```

For “How long can I keep a book?”, pgvector ranks *Book loans* among the two closest passages. Qwen reads the passage text and answers “14 days.”

## Setup

From `patterns/rag/persisted`, use the repository's Python 3.14 environment and start Ollama. Start Docker Desktop as well.

```bash
test -x ../../../.venv/bin/python || uv venv --python 3.14 ../../../.venv
uv pip install --python ../../../.venv/bin/python -r ../../../requirements.txt
ollama pull nomic-embed-text
ollama pull qwen3.5:latest
```

## Start PostgreSQL

Keep the ignored `.env` file with the Docker volume.

```bash
umask 077
test -f .env || printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env
docker compose up -d --wait
```

## Index and ask in one run

**Each launch replaces the demo table `library_sections`** on `127.0.0.1:55433` because `overwrite_existing=True`. This recalculates the six embeddings and discards any manual edits to the table.

```bash
../../../.venv/bin/python src/postgres.py
```

After `Indexed 6 sections in PostgreSQL.`, ask **How long can I keep a book?** Look for *Book loans* in the tool result and **14 days** in the answer.

## Verify persistence

Restart PostgreSQL and run the test directly. It opens the saved table without calling `main()`, so it can verify that the vectors survived the restart.

```bash
docker compose restart postgres
docker compose up -d --wait
../../../.venv/bin/python -m pytest tests -q
```

Stop the service with `docker compose down`. The named volume keeps the table.
