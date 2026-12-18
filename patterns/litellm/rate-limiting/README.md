# Rate limiting with LiteLLM

Allow one request per minute and observe HTTP 429.

![Rate limiting through LiteLLM and local Ollama](docs/architecture-flow.svg)

## How `enforce_model_rate_limits` works

```text
                  Python client
                        │
                        ▼
                 LiteLLM Gateway
                        │
                        ▼
            optional_pre_call_checks
                        │
                        ▼
           enforce_model_rate_limits
                        │
                        ▼
           Request count > rpm (1)?
                        │
            ┌───────────┴───────────┐
            No                     Yes
            │                       │
            ▼                       ▼
          Ollama                 HTTP 429
            │                Too Many Requests
            ▼
         HTTP 200
```

In [config.yaml](config.yaml), `rpm: 1` allows one request per minute for the `translator` deployment. Adding `enforce_model_rate_limits` to `optional_pre_call_checks` tells LiteLLM to count each request and check the limit before calling Ollama.

1. **First request — “Buenos días.”** The count reaches 1. LiteLLM forwards the request to Ollama and returns the translation with HTTP 200.
2. **Second request — “Buenas noches.”** The count reaches 2 in the same window. LiteLLM returns HTTP 429 immediately. Ollama never receives this request.

The counter is local to this proxy process. Wait 60 seconds or restart the gateway before repeating the demo or running the test. A 429 in the proxy log is expected.

## Run

Complete the [shared setup](../README.md#setup). From the repository root in terminal one, start the gateway and wait for port 4103.

```bash
cd patterns/litellm/rate-limiting
./gateway.sh
```

From the repository root in terminal two, run the [client](src/rate_limit.py).

```bash
cd patterns/litellm/rate-limiting
../../../.venv/bin/python src/rate_limit.py
```

### Example output

```text
HTTP 200 | Buenos días. | Good morning.
HTTP 429 | Buenas noches. | Rate limit reached.
```

## Verify

With the default YAML and a freshly started gateway, run the [integration test](tests/test_rate_limit.py) from this directory.

```bash
../../../.venv/bin/python -m pytest -q
```
