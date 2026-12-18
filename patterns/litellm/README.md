# LiteLLM with local Ollama

Each example translates Spanish into English. Start with the [routing configuration](model-routing/config.yaml). The Python client always requests `translator` through the OpenAI-compatible HTTP API.

| Example | What changes in LiteLLM | Port |
| --- | --- | --- |
| [Model routing](model-routing/README.md) | Resolve the `translator` alias to a local Ollama model. | 4101 |
| [Model fallback](model-fallback/README.md) | Use Qwen when the primary model is unavailable. | 4102 |
| [Rate limiting](rate-limiting/README.md) | Allow one request per minute and observe HTTP 429. | 4103 |
| [Tag-based routing](tag-based-routing/README.md) | Route the same alias by HTTP header. | 4104 |

## Setup

Start Ollama and run these commands from the repository root. Skip the Python setup if the shared environment is ready.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull llama3.1:8b
ollama pull qwen3.5:latest
```

Open the example in two terminals. Run `./gateway.sh` in the first and the Python command in its README in the second. Stop the proxy with Ctrl+C.

The clients use the shared Python environment. Each launcher runs LiteLLM Proxy 1.114.1 with `uvx` to isolate its dependencies from FastAgent and LangChain. The first launch downloads the CLI and generates a random local master key in the example's ignored `.env`. Keep that file private. The proxy binds to loopback only. No cloud API key is needed.

LiteLLM may log `Packaged UI ... invalid or incomplete` about its optional admin dashboard. These examples use only the HTTP API. Look for `Application startup complete` and the local port.
