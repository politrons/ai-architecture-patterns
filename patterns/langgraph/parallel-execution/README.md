# Parallel execution with LangGraph

Translate one library notice into Spanish and French. A single call to `graph.invoke()` starts both branches and returns a bilingual announcement.

![LangGraph starts two translation nodes and waits for both before combining their outputs](docs/architecture-flow.svg)

## How fan-out and fan-in work

```text
                      START
                   state["notice"]
                         │
             ┌───────────┴───────────┐
             ▼                       ▼
      translate_spanish        translate_french
         Qwen 3.5                Qwen 3.5
             │                       │
      state["spanish"]         state["french"]
             │                       │
             └───────────┬───────────┘
                         ▼
                      combine
                state["announcement"]
                         │
                         ▼
                        END
```

In [parallel_execution.py](src/parallel_execution.py), both edges leave `START`. LangGraph schedules both nodes in the same step. Each reads the original English notice and writes a different field, so neither translation overwrites the other.

```python
graph.add_edge(START, "translate_spanish")
graph.add_edge(START, "translate_french")
graph.add_edge(["translate_spanish", "translate_french"], "combine")
```

The list in the last line tells LangGraph to wait for **both** translations. If French finishes first, `combine` still receives both fields and prints Spanish first. Combining the results uses plain Python and makes no additional model call.

LangGraph can send both requests concurrently. Ollama may queue them depending on its settings and available memory.

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). From the repository root, run

```bash
ollama pull qwen3.5:latest
cd patterns/langgraph/parallel-execution
../../../.venv/bin/python src/parallel_execution.py
```

### Example output

```text
EN: The library closes at 5 PM today.
ES: La biblioteca cierra a las 5 de la tarde hoy.
FR: La bibliothèque ferme à 17 heures aujourd'hui.
```

## Verify

From this directory, run the [test](tests/test_parallel_execution.py) without Ollama. A test double blocks each translation until both have started. The test checks that the graph then runs `combine` exactly once.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
