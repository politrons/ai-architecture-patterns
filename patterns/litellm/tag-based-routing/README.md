# Tag-based routing with LiteLLM

Send the same Spanish sentence twice to `translator`. Only the HTTP header `x-litellm-tags` changes.

![LiteLLM routes standard requests to Llama and premium requests to Qwen](docs/architecture-flow.svg)

## How the request header selects a model

```text
              HTTP request
           model = translator
                   │
                   ▼
            LiteLLM Gateway
                   │
            x-litellm-tags
                   │
          ┌────────┴────────┐
          ▼                 ▼
       standard           premium
          │                 │
          ▼                 ▼
     llama3.1:8b      qwen3.5:latest
```

1. The [Python client](src/tag_routing.py) sends the same prompt and model alias with each request.
2. In [config.yaml](config.yaml), both deployments share `model_name: translator`. With `enable_tag_filtering: true`, LiteLLM matches the request tag against each deployment's `litellm_params.tags` before calling Ollama.
3. The client prints the response header `x-litellm-model-name` so you can see which model answered even when the translations match.

The client chooses its own tier for this demo. For paid access, derive the tier from an authenticated account and replace any client-supplied tag at a trusted gateway.

## Run

Complete the [shared setup](../README.md#setup). In terminal one, start the gateway from the repository root and wait for port 4104.

```bash
cd patterns/litellm/tag-based-routing
./gateway.sh
```

In terminal two, run the client from the repository root.

```bash
cd patterns/litellm/tag-based-routing
../../../.venv/bin/python src/tag_routing.py
```

### Example output

```text
standard | ollama_chat/llama3.1:8b | Good morning, how are you?
premium | ollama_chat/qwen3.5:latest | Good morning, how are you?
```

## Verify

Keep the gateway running. In terminal two, run the [integration tests](tests/test_tag_routing.py) to check both model headers and translations.

```bash
../../../.venv/bin/python -m pytest -q
```
