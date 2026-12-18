# Semantic caching with LiteLLM

Ask three questions and watch Llama generate only two answers. LiteLLM reuses the first answer when the second question asks the same thing in different words.

![LiteLLM compares Nomic embeddings in Redis and calls Llama only on a cache miss](docs/architecture-flow.svg)

## How a question becomes a cache hit

```text
                Python client
                      │
                      ▼
               LiteLLM Gateway
                      │
                      ▼
        Ollama · nomic-embed-text
                      │
                Query vector
                      │
                      ▼
       RedisVL · Redis vector search
                      │
           Cosine similarity ≥ 0.90?
                      │
           ┌──────────┴──────────┐
           No                   Yes
           ▼                     ▼
          MISS                  HIT
           │                     │
           ▼                     │
  Ollama · llama3.1:8b           │
           │                     │
           ▼                     ▼
  Store question vector    Read stored answer
  and answer in Redis            │
           │                     │
           └──────────┬──────────┘
                      ▼
               Client response
```

1. **France.** The [client](src/semantic_cache.py) requests `assistant`. LiteLLM calls the `embeddings` alias in [config.yaml](config.yaml) to turn the question into a vector. With no match, Llama generates the answer and LiteLLM stores it in Redis.
2. **France, rephrased.** RedisVL finds the first question with a cosine similarity of 0.958 in our run. This clears `similarity_threshold: 0.90`, so LiteLLM returns the saved answer and skips Llama. The embedding and Redis lookup still run.
3. **Japan.** The new question falls below the threshold. Llama generates a fresh answer.

Each run shares a new cache namespace across its three requests. This makes the demo repeatable without clearing Redis. Entries expire after 300 seconds. A lower threshold can reuse an answer for the wrong question. Test similar questions with different answers before tuning it.

## Run

Start Docker and Ollama. From the repository root in terminal one, use the [shared Python setup](../README.md#setup) if needed. This example uses Llama and Nomic.

```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
cd patterns/litellm/semantic-caching
docker compose up -d
./gateway.sh
```

[Redis 8](compose.yaml) includes vector search and runs on loopback port 16379. The [launcher](gateway.sh) loads RedisVL alongside LiteLLM. Wait for the gateway to listen on port 4106.

From the repository root in terminal two, run the client.

```bash
cd patterns/litellm/semantic-caching
../../../.venv/bin/python src/semantic_cache.py
```

### Example output

```text
MISS | What is the capital of France? | The capital of France is Paris.
HIT (0.958) | Can you tell me the capital of France? | The capital of France is Paris.
MISS | What is the capital of Japan? | The capital of Japan is Tokyo.
```

The client reads `x-litellm-cache-key` and `x-litellm-semantic-similarity` from the response headers. One avoided generation out of three does not imply a one-third reduction in total cost.

## Verify and stop

In terminal two, run the [integration test](tests/test_semantic_cache.py). It checks that only the paraphrase reuses the original response ID and that the answers mention Paris and Tokyo respectively.

```bash
../../../.venv/bin/python -m pytest -q
```

Stop the gateway with Ctrl+C. LiteLLM 1.114.1 reports `NotImplementedError` in `BaseCache.disconnect()` on shutdown. The proxy process exits. Run the following command in this directory to remove the demo's temporary Redis container and its cache.

```bash
docker compose down
```
