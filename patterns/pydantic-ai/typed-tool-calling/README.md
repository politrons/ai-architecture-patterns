# Typed tool calling with Pydantic AI

Ask [the library agent](src/library_tools.py) about opening hours, membership fees or book loans. Qwen chooses a tool from its name, description and argument schema. The prompt contains no routing rules.

![Qwen chooses a tool, Pydantic AI validates its arguments and Python supplies the result](docs/architecture-flow.svg)

## Full flow from question to answer

```text
        "How much is a two-year membership?"
                         │
                         ▼
           library_agent.run_sync(question)
                         │
                         ▼
          Pydantic AI sends the question,
          instructions and three tool schemas
          ├── get_opening_hours(day)
          ├── get_membership_fee(years)
          └── get_loan_period(branch)
                         │
                         ▼
             Qwen chooses a tool ◄───────────────┐
                         │                       │
                         ▼                       │
        get_membership_fee({"years": 2})         │
                         │                       │
                         ▼                       │
         Pydantic AI checks years: PositiveInt   │
                         ├── Invalid → feedback ─┘
                         ▼ Valid
             _get_membership_fee(years=2)
                         │
                         ▼
              Python returns "50 euros"
                         │
                         ▼
         Pydantic AI sends the result to Qwen
                         │
                         ▼
          "A two-year membership costs 50 euros."
```

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). From the repository root, run

```bash
ollama pull qwen3.5:latest
cd patterns/pydantic-ai/typed-tool-calling
../../../.venv/bin/python src/library_tools.py
```

Run the script once per question. The CLI prints the requested tool and arguments before the final answer.

| Question | Tool request | Expected result |
| --- | --- | --- |
| Is the library open on Sunday? | `get_opening_hours(day="Sunday")` | Closed |
| When does the library close on Tuesday? | `get_opening_hours(day="Tuesday")` | 5 PM |
| How much is a two-year membership? | `get_membership_fee(years=2)` | 50 euros |
| How long can I borrow a book from Riverside? | `get_loan_period(branch="Riverside")` | 21 days |

## What the decorator does

`@library_agent.tool_plain` registers a Python function that needs no `RunContext`. Pydantic AI turns its parameter annotations into a JSON schema. The decorator gives Qwen a public tool name and a description. The Python implementation stays local.

`Literal` limits the day and branch to the listed values. `PositiveInt` requires a positive integer. If Qwen requests zero years, Pydantic AI sends back a validation error before the fee calculation runs. A valid argument can still refer to the wrong branch, so the CLI shows what Qwen chose.

## Verify

From this directory, run `../../../.venv/bin/python -m pytest -q`. A `FunctionModel` test double requests an invalid argument and then corrects it after receiving feedback. The tests exercise all three real Python tools offline.
