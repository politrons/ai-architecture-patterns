# LLM as a judge with DSPy and Ollama

Llama 3.1 answers a library question. Qwen 3.5 then reviews the answer against the same two passages and explains its verdict. Both models run locally.

![One question, two passages and a separate judge](docs/architecture-flow.svg)

## Multilingual vector search with nomic-embed-text-v2-moe

`dspy.Embedder` calls the same Nomic model through Ollama for both English passages and user questions. A Spanish question can therefore match an English passage directly, without a translation step.

```text
     INDEXING · once at startup              RETRIEVAL · per question

           library.txt                             User question
                │                                        │
                ▼                                        ▼
      6 passages (one per line)                   retrieve(question)
                │                                        │
                ▼                                        ▼
          dspy.Embedder                            dspy.Embedder
     nomic-embed-text-v2-moe                  nomic-embed-text-v2-moe
                │                                        │
                ▼                                        ▼
        6 × 768 values                             1 × 768 values
                │                                        │
                ▼                                        ▼
    dspy.retrievers.Embeddings ───────────────► Cosine similarity
     Passages and vectors in RAM                         │
                                                         ▼
                                              Top 2 lines as text
                                                         │
                                                         ▼
                                               Llama 3.1 · generator
                                               Question + context
                                                         │
                                                         ▼
                                                Qwen 3.5 · judge
                                         Same inputs + Llama’s answer
                                                         │
                                                         ▼
                                            Score (0–3) + explanation
```

For example, try **¿Cuántos días puedo tener un libro en préstamo?** Look for **Members can borrow books for 14 days.** under `Evidence`. DSPy ranks the six passages by cosine similarity and returns the closest two (`k=2`). Qwen reviews the same evidence without running a second search.

## Run

From the repository root with Ollama running, use the shared Python environment.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull nomic-embed-text-v2-moe
ollama pull llama3.1:8b
ollama pull qwen3.5:latest
cd patterns/dspy/llm-as-a-judge
../../../.venv/bin/python src/judge.py
```

Ask **How long can I keep a book?** Press Enter on a blank line to exit.

## Two LLMs, two predictions

In [judge.py](src/judge.py), each `dspy.Signature` defines the inputs and expected outputs. `with_instructions()` returns a new signature with the same fields and explicit instructions for the generator or judge. Calling `dspy.Predict` with those inputs lets DSPy format the request and parse the reply into typed fields. The `lm=` argument selects the model.

| Predictor | Model | Inputs | Predicted outputs |
| --- | --- | --- | --- |
| `answer_generator` · `AnswerQuestion` | Llama 3.1 | `question`, `retrieved_context` | `answer` |
| `judge` · `JudgeAnswer` | Qwen 3.5 | `question`, `retrieved_context`, `answer` | `explanation`, `relevant`, `accurate`, `grounded` |

### Follow one answer

1. **Retrieve once.** For “How long can I keep a book?”, `retrieve(question).passages` returns two lines from the [handbook](documents/library.txt). DSPy calls these text snippets *passages*. We name the list `retrieved_context`. Both models receive the text about 14-day loans and 30-day replacements.
2. **Generate.** Llama predicts `answer`, for example “You can keep a book for 14 days.”
3. **Judge.** In `judge(..., answer=answer)`, the left side names Qwen's input field. The right side supplies Llama's output. Qwen checks that answer against the question and context. It never needs to generate a second answer for comparison.
4. **Score.** Python sums the three booleans in `verdict`. Each `True` adds one point. The explanation is displayed separately.

| Check | What Qwen reviews |
| --- | --- |
| Relevance | Does the answer address the question? |
| Accuracy | Does it give the correct answer according to the retrieved evidence? |
| Groundedness | Does the evidence support every factual claim, including extra details? |

## Try a plausible mistake

The handbook gives **14 days** to borrow a book and **30 days** to replace a lost one. In a local run, Llama answered 14 days and received 3/3. The [negative test](tests/test_judge.py) gives Qwen a deliberately incorrect 30-day loan. It received 1/3 for relevance alone.

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```

The score expresses the judge's assessment of the retrieved passages. A judge can make mistakes or miss evidence that retrieval left out. DSPy may reuse cached responses on repeated runs.
