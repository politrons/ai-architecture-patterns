# Conditional routing with LangGraph

Ask a library question and watch LangGraph choose one of three paths. Qwen classifies the question once through local Ollama. Each answer comes from a small Python function.

![LangGraph routes a question by topic to opening hours, membership fees or help](docs/architecture-flow.svg)

## How the conditional edge works

```text
                     START · question
                            │
                            ▼
                  classify · Qwen 3.5
                            │
                     state["topic"]
                            │
               add_conditional_edges
            ┌───────────────┼───────────────┐
          hours           price           other
            ▼               ▼               ▼
      opening_hours   membership_fee       help
            │               │               │
            └───────────────┼───────────────┘
                            ▼
                       END · answer
```

In [conditional_routing.py](src/conditional_routing.py), `build_graph()` registers the nodes and edges. `compile()` prepares the graph for execution. Each question starts a fresh run.

1. **Start.** For “How much does membership cost?”, the initial state contains only `question`. The `NotRequired` fields appear as nodes write them.
2. **Classify.** Ollama's `format` restricts Qwen to three labels. The `classify` node returns `{"topic": "price"}`, which LangGraph merges into the state.
3. **Choose a path.** LangGraph calls `lambda state: state["topic"]` after that update. The mapping in `add_conditional_edges` sends `price` to `membership_fee`. The other two nodes never run.
4. **Finish.** The selected node writes `answer` and follows its edge to `END`.

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). From the repository root, run

```bash
ollama pull qwen3.5:latest
cd patterns/langgraph/conditional-routing
../../../.venv/bin/python src/conditional_routing.py
```

Try the questions below. Press Enter on a blank line to exit.

| Question | Topic | Node |
| --- | --- | --- |
| When does the library close? | `hours` | `opening_hours` |
| How much does membership cost? | `price` | `membership_fee` |
| Can I reserve a study room? | `other` | `help` |

### Example output

`stream_mode="updates"` shows each executed node and the fields it wrote.

```text
Ask a library question (Enter to exit): How much does membership cost?
{'classify': {'topic': 'price'}}
{'membership_fee': {'answer': 'Annual library membership costs 25 euros.'}}
```

## Verify

Run the [integration tests](tests/test_conditional_routing.py) from this directory with Ollama running. Each test checks the classification, the selected answer and the number of nodes executed.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
