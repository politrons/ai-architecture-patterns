# Cyclic workflows with LangGraph

A library receives three updates to the same notice. LangGraph runs the `revise` node once per update. Each time, Qwen receives the latest notice and the next instruction.

![LangGraph cycles through pending notice updates and stops when the list is empty](docs/architecture-flow.svg)

## How the graph repeats a node

```text
              START
                │
                ▼
       Any pending updates? ◄───────────────┐
                │                           │
         ┌──────┴──────┐                    │
         No            Yes                  │
         ▼              ▼                   │
        END           revise                │
                        │                   │
                 Ollama · Qwen 3.5          │
                        │                   │
                Save revised notice         │
                Remove first update ────────┘
```

In [cyclic_workflow.py](src/cyclic_workflow.py), both conditional edges use the same Python function to choose the next step.

```python
graph.add_conditional_edges(START, _next_step)
graph.add_conditional_edges("revise", _next_step)
```

1. **Enter.** At `START`, LangGraph calls `_next_step(state)`. An empty `pending` list goes straight to `END`, with zero model calls.
2. **Revise.** The line `update, *remaining = state["pending"]` takes the first instruction and collects the rest in a new list. Qwen edits the current notice. The node returns the revised text and the shorter list.
3. **Repeat or stop.** After applying that update, LangGraph calls `_next_step` again. Returning `"revise"` sends execution back to the same node. Returning `END` finishes the run.

The `for` loop in `main()` displays each state from `stream_mode="values"`. Calling `graph.invoke(initial)` runs the same cycle and returns just the final state.

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). From the repository root, run

```bash
ollama pull qwen3.5:latest
cd patterns/langgraph/cyclic-workflows
../../../.venv/bin/python src/cyclic_workflow.py
```

### Example output

```text
Pending: 3 | The library closes at 5 PM today.
Pending: 2 | Notice: The library closes at 6 PM today.
Pending: 1 | Notice: The library closes at 6 PM today, and the study rooms are closed today.
Pending: 0 | Notice: The library closes at 7 PM today, and the study rooms are closed today.
```

The first line is the initial state. The next three lines are model calls. The final update changes the closing time while keeping the study room notice from the previous step. To see the early exit, set `"pending": []` in `main()`.

## Verify

From this directory, run the [tests](tests/test_cyclic_workflow.py) without Ollama. They check that each revision receives the previous result and that an empty list skips the model.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
