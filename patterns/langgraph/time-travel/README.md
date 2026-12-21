# Time travel with LangGraph

The library changes its closing time after a notice has been prepared. Reuse the saved title and run only the final formatting step again. This example uses LangGraph and Python only.

![Fork a checkpoint and rerun only the last step with a different closing time.](docs/architecture-flow.svg)

## How the fork works

```text
          START · Central, 5 PM
                    │
                 prepare
                    │
             saved checkpoint
                    │
         ┌──────────┴────────────┐
         │                       │
    Original run            update_state
         │                   time = 7 PM
         ▼                       ▼
   format_notice           format_notice
         │                       │
         ▼                       ▼
     END · 5 PM               END · 7 PM
```

```python
fork = graph.update_state(checkpoint.config, {"closing_time": "7 PM"})
revised = graph.invoke(None, fork)
```

1. `compile(checkpointer=InMemorySaver())` enables checkpoints. The first `invoke` runs the whole graph with `thread_id="library"` and produces the 5 PM notice.
2. `get_state_history(thread)` returns saved snapshots. The Python `next(...)` expression selects one whose `snapshot.next` is `("format_notice",)`. The title already exists at that point.
3. `checkpoint.config` identifies that exact point in the thread. `update_state` creates a new checkpoint with the revised time and returns its configuration. The original snapshots remain available.
4. Passing `None` with that configuration resumes the fork. Only `format_notice` runs again. Both versions use the same title.

The checkpoints live in memory and disappear when the process exits.

## Run

Use the [shared Python environment](../../../README.md#running-a-project). Run the [example](src/time_travel.py) from the repository root.

```bash
cd patterns/langgraph/time-travel
../../../.venv/bin/python src/time_travel.py
```

### Example output

```text
Original: Central Library | We close at 5 PM today.
Fork: Central Library | We close at 7 PM today.
```

## Verify

The test checks that the fork runs only the last node and that the original checkpoint still contains the 5 PM notice. Run [pytest](tests/test_time_travel.py) from this directory. The test uses the real in-memory checkpointer.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
