# 03 · Hybrid RAG with Elasticsearch

The [RAG agent](src/hybrid_rag_agent.py) searches the [local handbook](documents/library.md) by meaning and keywords. Compare the similar policy references for lost books and lost cards.

In [elastic.py](src/elastic.py), `DoclingLoader` reads Markdown and `HierarchicalChunker` splits it by document structure. For this handbook, each policy produces one LangChain `Document`. The heading appears in the text and in `metadata["dl_meta"]["headings"]`.

`create_retriever_tool` exposes the retriever as `search_library` to Qwen. Look for the tool call, retrieved passages and final answer in the terminal.

![Hybrid agent, BM25 and vector retrieval flow](docs/architecture-flow.svg)

## Embeddings and hybrid search with nomic-embed-text and BM25

On each launch, `main()` embeds the six passages and saves them in Elasticsearch before asking for a question. Each tool call searches the same index twice. Only the vector search needs a query embedding.

```text
                 1. INDEX AT STARTUP

                       library.md
                           │
                           ▼
           DoclingLoader + HierarchicalChunker
                           │
                  6 LangChain documents
              ┌────────────┴────────────┐
              ▼                         ▼
       nomic-embed-text           Passage text
       6 × 768 values             and metadata
              └────────────┬────────────┘
                           ▼
                   Elasticsearch
              library-sections-docling

                 2. ASK AND RETRIEVE

                     User question
                           │
                           ▼
                    Qwen 3.5 agent
                           │
                           ▼
                   search_library tool
                           │
                           ▼
                   EnsembleRetriever
              ┌────────────┴────────────┐
              ▼                         ▼
       nomic-embed-text             Query text
       1 × 768 values                   │
              │                         │
              ▼                         ▼
    Elasticsearch vector search   Elasticsearch BM25
        Top 2 by meaning           Top 2 by keywords
          Weight 0.4                 Weight 0.6
              └────────────┬────────────┘
                           ▼
              LangChain weighted RRF
              Merge ranks, remove duplicates
                           │
                           ▼
                    Qwen 3.5 agent
                           │
                           ▼
                      Final answer
```

For `REF-2026-042`, BM25 matches terms in the policy code while vector search compares the query with the passage vectors. Both rank *Lost books* first in this example, so Qwen receives that passage once.

## Setup

From `patterns/rag/hybrid`, use the repository's Python 3.14 environment and start Ollama. Start Docker Desktop as well.

```bash
test -x ../../../.venv/bin/python || uv venv --python 3.14 ../../../.venv
uv pip install --python ../../../.venv/bin/python -r ../../../requirements.txt
ollama pull nomic-embed-text
ollama pull qwen3.5:latest
```

## Start Elasticsearch

Keep the ignored `.env` file with the Docker volume.

```bash
umask 077
test -f .env || printf 'ELASTIC_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env
docker compose up -d --wait
```

## Index and ask in one run

**Each launch deletes the demo index `library-sections-docling`** on `127.0.0.1:19200` if it exists. `add_documents()` recreates it from the current handbook and generates document IDs automatically. Removed or renamed sections leave no stale entries.

```bash
../../../.venv/bin/python src/elastic.py
```

Ask **What does REF-2026-042 specify?** The agent should cite *Lost books* and **30 days**. Run again with **REF-2026-043** to find *Lost cards* and **24 hours**.

## Why two searches?

In [elastic.py](src/elastic.py), two retrievers read the same index. Each returns up to two sections. These were the ranks for `REF-2026-042` in the local demo.

| Search | First | Second |
| --- | --- | --- |
| Dense vectors | Lost books | Lost cards |
| BM25 keywords | Lost books | Lost cards |
| Weighted RRF | Lost books | Lost cards |

LangChain's `EnsembleRetriever` combines ranks and removes duplicates. The example gives BM25 a slightly higher weight (0.6) than vectors (0.4) to favor policy codes. Elasticsearch Basic runs both searches. LangChain performs reciprocal rank fusion (RRF) because server-side RRF required a different license in this setup.

```bash
../../../.venv/bin/python -m pytest tests -q
```

Stop the service with `docker compose down`. The named volume keeps the index.
