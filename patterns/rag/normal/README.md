# 01 · In-memory RAG

The [RAG agent](src/in_memory_rag_agent.py) searches the [local handbook](documents/library.md) with LangChain’s in-memory vector store.

In [in_memory.py](src/in_memory.py), `DoclingLoader` reads Markdown and `HierarchicalChunker` splits it by document structure. For this handbook, each policy produces one LangChain `Document`. The heading appears in the text and in `metadata["dl_meta"]["headings"]`.

`create_retriever_tool` exposes the retriever as `search_library` to Qwen. Look for the tool call, retrieved passages and final answer in the terminal.

![In-memory agent and retrieval flow](docs/architecture-flow.svg)

## Multilingual vector search with nomic-embed-text-v2-moe

On each launch, [nomic-embed-text-v2-moe](https://ollama.com/library/nomic-embed-text-v2-moe) embeds the six English passages. It maps Spanish queries into the same vector space, so `InMemoryVectorStore` can compare them directly without a translation step.

```text
       INDEXING                         RETRIEVAL

       library.md                       User question
           │                                 │
           ▼                                 ▼
     DoclingLoader                     Qwen 3.5 agent
           │                                 │
           ▼                                 ▼
  HierarchicalChunker                 search_library tool
           │                                 │
           ▼                                 ▼
   6 LangChain documents               LangChain retriever
           │                                 │
           ▼                                 ▼
 nomic-embed-text-v2-moe            nomic-embed-text-v2-moe
    embed_documents()                  embed_query()
           │                                 │
     6 × 768 values                    1 × 768 values
           │                                 │
           ▼                                 ▼
   InMemoryVectorStore ──────────────► Cosine similarity
   Text, metadata and vectors                │
                                             ▼
                                      Top 2 passages
                                             │
                                             ▼
                                       Qwen 3.5 agent
                                             │
                                             ▼
                                       Final answer
```

For “How much does it cost to become a member?”, the store compares the query vector with the six passage vectors. Qwen receives the two closest passages as text and uses *Membership* to answer “25 euros per year.”

In [the agent](src/in_memory_rag_agent.py), `EMBEDDINGS` is a Python variable. The string in `model="nomic-embed-text-v2-moe"` identifies the Ollama model. Use `ollama show nomic-embed-text-v2-moe` to verify the 768 dimensions.

## Setup

From `patterns/rag/normal`, use the repository's Python 3.14 environment and start Ollama.

```bash
test -x ../../../.venv/bin/python || uv venv --python 3.14 ../../../.venv
uv pip install --python ../../../.venv/bin/python -r ../../../requirements.txt
ollama pull nomic-embed-text-v2-moe
ollama pull qwen3.5:latest
```

## Run

Run the following command and enter **How much does it cost to become a member?**

```bash
../../../.venv/bin/python src/in_memory.py
```

Look for *Membership* in the tool result and **25 euros** in the answer.

## Try a Spanish question against the English handbook

Run the same command again and ask **¿A qué hora abre la biblioteca?** Check the terminal trace.

1. Qwen passes the Spanish question unchanged to `search_library`.
2. The retriever ranks *Opening hours* first. The passage is still in English.
3. Qwen uses that passage to answer in Spanish. In the local run, it reported 9 AM to 5 PM, Monday through Friday.

The [retrieval test](tests/test_in_memory.py) sends the Spanish query directly to the retriever, so the test isolates multilingual search from Qwen's answer generation.

## What to inspect

In [in_memory.py](src/in_memory.py), `from_documents()` embeds all six sections on each launch. `as_retriever(search_kwargs={"k": 2})` retrieves the two closest sections by cosine similarity. Exiting Python discards the vectors.

```bash
../../../.venv/bin/python -m pytest tests -q
```
