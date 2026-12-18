# Model fallback with LiteLLM

Use Qwen when the primary model is unavailable.

![Model fallback through LiteLLM and local Ollama](docs/architecture-flow.svg)

## How LiteLLM switches to the backup

```text
        Python client
              │
              ▼
       LiteLLM Gateway
              │
              ▼
          translator
              │
              ▼
    llama3.1:missing-demo
              │
              ▼
  HTTP 404 · Model not found
              │
              ▼
   LiteLLM checks fallbacks
              │
              ▼
            backup
              │
              ▼
        qwen3.5:latest
              │
              ▼
        HTTP 200 · OK
              │
              ▼
        Python client
```

The primary tag `llama3.1:missing-demo` is deliberately absent. Ollama rejects it. With `num_retries: 0`, LiteLLM immediately follows `translator: [backup]` in [config.yaml](config.yaml). The client sends one HTTP request and prints the serving model and fallback count from the response headers.

Change the primary tag to `llama3.1:8b` and restart the gateway to see zero fallbacks. Both models use the same Ollama instance, so this example requires a running Ollama server.

## Run

Complete the [shared setup](../README.md#setup). From the repository root in terminal one, start the gateway and wait for port 4102.

```bash
cd patterns/litellm/model-fallback
./gateway.sh
```

From the repository root in terminal two, run the [client](src/fallback.py).

```bash
cd patterns/litellm/model-fallback
../../../.venv/bin/python src/fallback.py
```

### Example output

```text
Model: ollama_chat/qwen3.5:latest
Fallback attempts: 1
Translation: Good morning, how are you?
```

## Verify

With the default YAML and a freshly started gateway, run the [integration test](tests/test_fallback.py) from this directory.

```bash
../../../.venv/bin/python -m pytest -q
```
