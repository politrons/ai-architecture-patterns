# Structured output with Pydantic AI

[main.py](src/main.py) asks local Qwen to extract a customer's name, age and city. Pydantic AI returns a validated `Customer` that Python can use directly.

![Qwen submits customer fields for validation and receives feedback on invalid replies](docs/architecture-flow.svg)

## Full flow from a sentence to a Customer

```text
      "My name is John Smith, I am 35 years old
       and I live in London."
                     │
                     ▼
      customer_agent.run_sync(description)
                     │
                     ▼
      Pydantic AI turns output_type=Customer
      into an output tool schema
                     │
                     ▼
      Qwen via Ollama ◄───────────────────────────┐
                     │                            │
                     ▼                            │
      Qwen submits name, age and city             │
                     │                            │
                     ▼                            │
      Pydantic validates the fields               │
      • Non-empty name and city                   │
      • Integer age from 0 to 120                 │
                     │                            │
          ┌──────────┴──────────┐                 │
          ▼                     ▼                 │
        Valid                Invalid              │
          │                     │                 │
          ▼                     ▼                 │
     result.output       Retries left? ── Yes ────┘
     is a Customer              │       Send the error
          │                     No      back to Qwen
          ▼                     ▼
     Print JSON and      UnexpectedModelBehavior
     request count       The CLI prints the error
```

## Run

Start Ollama and run these commands from the repository root. Skip the install if you already have the [shared environment](../../../README.md#running-a-project) with the latest requirements.

```bash
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull qwen3.5:latest
cd patterns/pydantic-ai/structured-output
../../../.venv/bin/python src/main.py
```

The `openai` extra supplies the HTTP client for Ollama's local `/v1` endpoint. No OpenAI account or API key is required.

```text
Describe a customer: My name is John Smith, I am 35 years old and I live in London.
{
  "name": "John Smith",
  "age": 35,
  "city": "London"
}
Model requests: 1
```

## What happens inside run_sync?

1. `output_type=Customer` lets Pydantic AI describe the expected fields to Qwen as an output tool. Qwen supplies the arguments.
2. Pydantic checks the fields. For example, `Field(ge=0, le=120)` accepts ages from 0 through 120.
3. If Qwen returns `age=250`, Pydantic AI sends the validation error back to Qwen. With `retries=3`, the model gets up to three more attempts after the first reply.
4. On success, `result.output.age` is a Python integer. If the attempts run out, the CLI reports the error.

Try changing the input age to 250. A model can substitute a plausible age that passes validation. The schema checks the values and types, but cannot prove they match the original sentence.

## Verify

From this directory, run `../../../.venv/bin/python -m pytest -q`. A Pydantic AI `FunctionModel` test double supplies predictable replies so both correction and exhaustion can be tested offline.
