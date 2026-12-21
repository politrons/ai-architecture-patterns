# Subgraphs with LangGraph

Turn an English library notice into a short Spanish bulletin. The parent sees one processing step. Inside that step, the child graph calls local Qwen twice.

![A parent graph uses a compiled translation workflow as one node.](docs/architecture-flow.svg)

## How the parent and child share state

```text
              START · notice
                    │
                    ▼
       ┌────────────────────────┐
       │ process_notice         │
       │                        │
       │   translate            │
       │       │ spanish        │
       │       ▼                │
       │   summarize            │
       └────────────┬───────────┘
                    │ summary
                    ▼
             format_bulletin
                    │
                    ▼
              END · bulletin
```

```python
graph.add_node("process_notice", _build_translation_graph())
```

1. `_build_translation_graph()` returns a compiled graph. Registering it with `add_node` lets LangGraph run the child when the parent reaches `process_notice`.
2. Both state definitions include `notice` and `summary`. The child reads the original notice and writes the summary back through those shared fields.
3. Only `TranslationState` declares `spanish`. This lets `summarize` read the full translation while keeping it out of the parent’s result.
4. The parent resumes at `format_bulletin` and adds the library label.

To inspect the boundary, print `result.keys()` in `main()`. The parent returns `notice`, `summary` and `bulletin`.

## Run

Start Ollama and use the [shared Python environment](../../../README.md#running-a-project). Run the [example](src/subgraphs.py) from the repository root.

```bash
ollama pull qwen3.5:latest
cd patterns/langgraph/subgraphs
../../../.venv/bin/python src/subgraphs.py
```

### Example output

```text
Biblioteca | La biblioteca cerrará hoy a las 17:00 por mantenimiento.
```

## Verify

The test checks the input to the second model call and the fields returned to the parent. Run [pytest](tests/test_subgraphs.py) from this directory. A test double replaces Ollama for repeatable results.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
