# Optimize a library classifier with DSPy and Ollama

Can DSPy find a clearer instruction for Qwen? The classifier assigns one label to each question. For example, “How many novels can I check out?” should return `book_loans`.

![DSPy optimization and evaluation flow](docs/architecture-flow.svg)

## Run

Start Ollama. From the repository root, install the shared dependencies and download Qwen if needed.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull qwen3.5:latest
cd patterns/dspy/prompt-optimization
../../../.venv/bin/python src/main.py
```

The `openai/` prefix selects the API format. DSPy sends requests to Ollama at `http://127.0.0.1:11434/v1`. The key `ollama` is a placeholder. No OpenAI account is required.

## Ask questions

At startup, `_optimize_classifier()` returns the classifier selected by DSPy. Each question then uses the same classifier. Press Enter on an empty line to exit.

```text
Ask a question: What time do you open?
Category: opening_hours
Ask a question: How do I join the library?
Category: membership
```

The other two labels are `book_loans` and `unknown`. The classifier identifies the topic of a question without looking up an answer.

## Follow one optimization

1. **Define the task.** In [main.py](src/main.py), the `ClassifyQuestion` docstring supplies the original instruction. Its output field lists the same four labels for every candidate. `dspy.Predict` asks Qwen to classify a question.
2. **Propose and select.** [The examples](src/examples.py) use `with_inputs("question")` to keep the reference answer out of the classifier input. `MIPROv2.compile()` uses eight training examples to propose instructions and four validation examples to select one. The two demo limits are zero so the final prompt contains no few-shot examples.
3. **Classify.** Each question goes straight to the selected classifier. Qwen's weights stay fixed.

## Optional evaluation

Run the tests from this directory. The `-s` flag shows the accuracy comparison.

```bash
../../../.venv/bin/python -m pytest -q -s
../../../.venv/bin/ruff check .
```

Only [pytest](tests/test_classifier.py) uses `dspy.Evaluate` to compare both classifiers on eight held-out questions. A tie is possible. MIPROv2 keeps the original instructions if no candidate beats them on validation.
