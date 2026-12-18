# Model routing with LiteLLM

Resolve the `translator` alias to a local Ollama model.

![Model routing through LiteLLM and local Ollama](docs/architecture-flow.svg)

The client sends `model="translator"`. LiteLLM matches `model_name` in [config.yaml](config.yaml) and sends the text to `litellm_params.model`. The client prints the actual deployment from the `x-litellm-model-name` header.

To switch models, replace `ollama_chat/llama3.1:8b` with `ollama_chat/qwen3.5:latest` in the YAML, restart the gateway and rerun the same client. The header should change even if the translation stays identical.

## Run

Complete the [shared setup](../README.md#setup). From the repository root in terminal one, start the gateway and wait for port 4101.

```bash
cd patterns/litellm/model-routing
./gateway.sh
```

From the repository root in terminal two, run the [client](src/routing.py).

```bash
cd patterns/litellm/model-routing
../../../.venv/bin/python src/routing.py
```

### Example output

```text
Model: ollama_chat/llama3.1:8b
Translation: Good morning, how are you?
```

## Verify

With the default YAML and a freshly started gateway, run the [integration test](tests/test_routing.py) from this directory.

```bash
../../../.venv/bin/python -m pytest -q
```
