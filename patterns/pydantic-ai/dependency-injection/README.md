# Dependency injection with Pydantic AI

How long can I borrow a book? [One agent](src/library_agent.py) answers for two library branches. The question and the model stay the same. Only the injected `LibraryService` changes.

![Pydantic AI gives the loan policy tool access to Central or Riverside through RunContext](docs/architecture-flow.svg)

## Full flow from question to answer

```text
        "How long can I borrow a book?"
                      │
                      ▼
       library = LibraryService("Central", 14)
       library_agent.run_sync(question, deps=library)
                      │
                      ▼
       Pydantic AI sends the question, instructions
       and the registered tool schema to Qwen
                      │
                      ▼
       Qwen requests book_loan_policy()
                      │
                      ▼
       Pydantic AI calls _book_loan_policy(ctx)
       with a RunContext for this run
                      │
                      ▼
       ctx.deps.loan_policy()
                      │
                      ▼
       "Central Library lends books for 14 days."
                      │
                      ▼
       Pydantic AI sends the tool result to Qwen
                      │
                      ▼
       Qwen writes the answer in result.output
                      │
                      ▼
       "You can borrow a book from Central
        Library for 14 days."
```

Qwen sees the tool name, description and parameters. The Python function chooses which service method to call. On the second run, `deps=LibraryService("Riverside", 21)` changes the answer to 21 days.

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). From the repository root, run

```bash
ollama pull qwen3.5:latest
cd patterns/pydantic-ai/dependency-injection
../../../.venv/bin/python src/library_agent.py
```

Example output with local Qwen

```text
How long can I borrow a book?
You can borrow a book from Central Library for 14 days.
You can borrow a book from Riverside Library for 21 days.
```

## How the tool gets its library

1. **Declare the type.** `deps_type=LibraryService` tells Pydantic AI what the agent expects. Python's `@dataclass` generates the constructor for the branch and its loan period.
2. **Supply an instance.** `run_sync(question, deps=library)` passes Central on the first run and Riverside on the second.
3. **Read the service.** When Qwen requests `book_loan_policy`, Pydantic AI calls the registered Python function with a `RunContext[LibraryService]`. The tool reads `ctx.deps.loan_policy()` and Qwen receives the returned text.

Change Riverside's loan period to 28 in `main()` and rerun. Central should still report 14 days.

## Verify

Run `../../../.venv/bin/python -m pytest -q` from this directory. Pydantic AI's `TestModel` calls the real tool offline so the test can check the policy for each run independently of Qwen's wording.
