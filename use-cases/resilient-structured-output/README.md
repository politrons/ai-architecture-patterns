# Model fallback with LiteLLM and structured output with Pydantic AI

What happens to the output contract when the primary model fails? [LiteLLM](../../patterns/litellm/model-fallback) switches from Llama to Qwen. [Pydantic AI](../../patterns/pydantic-ai/structured-output) checks the same `Customer` schema whichever model answers.

![LiteLLM model fallback and Pydantic AI validation with up to three corrections](docs/architecture-flow.svg)

## Follow one request

```text
“John Smith is 35 years old and lives in London.”
                       │
       Pydantic AI · output_type=Customer
                       │
       LiteLLM · customer-extractor ◄────────────┐
                       │                        │
       llama3.1:missing-demo → HTTP 404         │
                       │                        │
             MODEL FALLBACK                     │
                       ▼                        │
           backup · qwen3.5:latest              │
                       │                        │
         Pydantic validates Customer            │
             ├── Invalid → retry with feedback ─┘
             ├── Retries exhausted → error
             └── Valid → Customer(name="John Smith", age=35, city="London")
```

- **Model fallback** happens inside [config.yaml](config.yaml). The missing tag forces a real failure. With `num_retries: 0`, LiteLLM tries the backup immediately.
- **Validation retries** happen in [customer.py](src/customer.py). If an answer contains an age outside 0–120, Pydantic AI sends the error back through the same alias, up to three times. Each new request can trigger another fallback.

Both models run on the same Ollama instance. Stopping Ollama makes both unavailable.

## Run locally

Start Ollama. From the repository root, use the [shared Python setup](../../README.md#running-a-project) and pull the backup model with `ollama pull qwen3.5:latest`.

**Terminal 1** — wait for LiteLLM to start on port 4107.

```bash
cd use-cases/resilient-structured-output
./gateway.sh
```

The launcher runs the proxy with `uvx` and creates a local key in the ignored `.env`. The client uses Pydantic AI's `LiteLLMProvider` over the OpenAI-compatible API on localhost. No cloud account is required.

**Terminal 2** — from the repository root, run the client.

```bash
cd use-cases/resilient-structured-output
../../.venv/bin/python src/customer.py
```

```text
Describe a customer: My name is John Smith, I am 35 years old and I live in London.
Serving model: ollama_chat/qwen3.5:latest
Fallback attempts: 1
{
  "name": "John Smith",
  "age": 35,
  "city": "London"
}
```

The HTTPX response hook prints LiteLLM's model and fallback headers for each request. The JSON is the validated Python object rendered for display.

## Compare the two paths

- **Primary available.** Pull `llama3.1:8b`, replace `llama3.1:missing-demo` with `llama3.1:8b` in the YAML and restart the gateway. Repeat the same input and compare the headers.
- **Invalid reply.** Try an age of 250. If every reply is invalid, the CLI exits with an error after four attempts. A valid schema cannot guarantee factual accuracy if the model invents an in-range age.

With the default YAML and the gateway running, execute `../../.venv/bin/python -m pytest -q` in terminal 2. The integration test checks the actual serving model, fallback count and customer fields. Offline tests supply invalid outputs deterministically. Stop the proxy with Ctrl+C.
