# Cost tracking with LiteLLM

Translate one sentence with local Llama 3.1 and inspect the estimated cost of that request in the gateway terminal. The token counts come from Ollama. The USD prices are fictional and do not measure local hardware or electricity costs.

![LiteLLM sends the translation to Python and token usage and cost to a callback](docs/architecture-flow.svg)

## How LiteLLM estimates the cost

```text
             Python client
                   │
                   ▼
           LiteLLM Gateway
                   │
                   ▼
          Ollama · Llama 3.1
                   │
          Translation + usage
                   │
                   ▼
       LiteLLM applies token rates
                   │
         ┌─────────┴──────────┐
         ▼                    ▼
    HTTP response      CostTracker callback
         │                    │
         ▼                    ▼
    Client terminal     Gateway terminal
     Translation        Tokens + USD estimate
```

1. The [client](src/translate.py) requests `translator`. Ollama returns the translation and token counts.
2. LiteLLM applies the input and output prices in [config.yaml](config.yaml). It also exposes the estimate in the `x-litellm-response-cost` response header.
3. At startup, `callbacks: [src.cost_tracker.cost_tracker]` loads the `cost_tracker` instance from [src/cost_tracker.py](src/cost_tracker.py). After each successful request, LiteLLM calls `async_log_success_event`. The callback prints the model, token counts and `kwargs["response_cost"]` without logging the message text.

## Run

Complete the [shared setup](../README.md#setup). This example only needs `llama3.1:8b`.

In terminal one, start the gateway from the repository root and wait for port 4105.

```bash
cd patterns/litellm/cost-tracking
./gateway.sh
```

In terminal two, run the client from the repository root.

```bash
cd patterns/litellm/cost-tracking
../../../.venv/bin/python src/translate.py
```

### Example output

The client prints the translation in terminal two.

```text
Translation: Good morning, how are you?
```

The callback prints the estimated cost in terminal one.

```text
Cost tracking | llama3.1:8b | Input: 35 | Output: 8 | Estimated USD: 0.000102
```

| Tokens | Count | USD per token | Estimated USD |
| --- | ---: | ---: | ---: |
| Input | 35 | 0.000002 | 0.000070 |
| Output | 8 | 0.000004 | 0.000032 |
| **Total** | **43** | | **0.000102** |

## Verify

Keep the gateway running. In terminal two, run the [integration test](tests/test_cost_tracking.py) to compare the cost header with the token counts and YAML rates.

```bash
../../../.venv/bin/python -m pytest -q
```
