# Map-reduce with LangGraph

Give LangGraph a list of library notices. It schedules one summary per notice, then runs a single Python node to build a digest.

![Send one task per notice and merge the summaries into a digest.](docs/architecture-flow.svg)

## How three notices become three tasks

```text
                    START
                      │
              _dispatch_notices
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
        Send A      Send B      Send C
          │           │           │
          ▼           ▼           ▼
      summarize   summarize   summarize
        Qwen        Qwen        Qwen
          │           │           │
          ▼           ▼           ▼
         [A]         [B]         [C]
          │           │           │
          └───────────┼───────────┘
                      ▼
                operator.add
                      │
                  [A, B, C]
                      │
                      ▼
                   combine
                      │
                     join
                      │
                      ▼
                     END
```

```python
return [Send("summarize", notice) for notice in state["notices"]]
```

1. **Dispatch.** The graph registers `summarize` once. Each `Send` schedules a separate execution with one string as input. Try adding a fourth notice in `main()` and rerun the same graph.
2. **Map.** Each worker calls Qwen and returns a one-item list such as `{"summaries": ["The library closes at 5 PM."]}`. LangGraph schedules these tasks together. Ollama can still queue requests.
3. **Reduce.** In `Annotated[list[str], operator.add]`, the first part declares the field type. LangGraph uses the second part as the merge function. For lists, `operator.add` concatenates the worker outputs.
4. **Format.** After the workers finish, `combine` reads the merged list once and formats the digest.

In [Parallel execution](../parallel-execution/README.md), two predefined nodes write separate fields. Here the input length determines how many times the same node runs. Use one or more notices for this example.

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). Run the [example](src/map_reduce.py) from the repository root.

```bash
ollama pull qwen3.5:latest
cd patterns/langgraph/map-reduce
../../../.venv/bin/python src/map_reduce.py
```

### Example output

```text
- Due to maintenance, the library will close early today at 5 PM.
- Members can now borrow books for up to 14 days.
- The annual library membership fee is 25 euros.
```

## Verify

The tests use one and four notices to verify the number of tasks, the merged content and a single final reduction. Run [pytest](tests/test_map_reduce.py) from this directory. A test double replaces Ollama for repeatable results.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
