# Self-refinement with DSPy and Ollama

Can Qwen shorten a library reminder without losing the loan period? [refinement.py](src/refinement.py) gives Qwen the task and lets `dspy.Refine` manage feedback, retries and selection.

![Generate, score and refine a library notice](docs/architecture-flow.svg)

## Self-refinement with Qwen and dspy.Refine

The loan period comes directly from the caller. This example needs no embeddings or vector search. Python scores each draft, and the same Qwen model writes both the reminder and the feedback.

```text
       GENERATE AND SCORE                        REFINE OR FINISH

     refine(loan_period="14 days")
                  │
                  ▼
    dspy.Predict · LibraryNotice ◄─────────────── Hint for the next draft
                  │                                        ▲
                  ▼                                        │
       Qwen 3.5 via Ollama                       Qwen 3.5 via Ollama
         Write a reminder                          Suggest a change
                  │                                        ▲
                  ▼                                        │
      score_notice() · Python                    Draft + score + scoring
      +0.5 for "14 days"                            function source
      +0.5 for at most 8 words                             ▲
                  │                                        │
                  ▼                                        │
     dspy.Refine keeps the best draft                      │
                  │                                        │
                  ▼                                        │
       Score = 1.0 or 3 drafts? ─────── No ────────────────┘
                  │
                 Yes
                  ▼
      result.notice · best draft
```

## Run

Start Ollama and run these commands from the repository root.

```bash
test -x .venv/bin/python || uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
ollama pull qwen3.5:latest
cd patterns/dspy/self-refinement
../../../.venv/bin/python src/refinement.py
```

The `openai/` prefix selects the API format. Qwen runs locally through Ollama on port 11434.

## How one call to `refine()` produced two drafts

`dspy.Refine(...)` configures the loop. Calling `refine(loan_period="14 days")` once starts it inside DSPy's `Refine.forward()`. We pass the predictor (`module=notice_generator`) and the scoring function (`reward_fn=score_notice`) so DSPy can run both on every attempt.

1. **Generate.** Qwen writes a friendly reminder. The initial instructions deliberately omit the eight-word limit.
2. **Score.** Python runs `score_notice`. The first draft earns 0.5 for including `14 days` and misses the other 0.5 because it exceeds eight words. We set `threshold=1.0`, so 0.5 falls short.
3. **Request feedback.** With attempts left, DSPy sends Qwen the draft, score, target and source code of `score_notice` in a separate call. DSPy reads that code with `inspect.getsource(reward_fn)` when it builds the loop.
4. **Identify the mistake.** The score alone cannot tell Qwen which check failed. Reading `len(notice.split()) <= 8` alongside the draft lets Qwen suggest shortening it while keeping `14 days`.
5. **Retry and score again.** DSPy adds the advice as a temporary input called `hint_` and runs the same predictor with the original loan period. The second draft earns 1.0, so DSPy stops and returns it.

```text
refine(loan_period="14 days")             One application call
  ├─ Draft 1    Qwen → score_notice       0.5 < 1.0
  ├─ Feedback   Qwen → hint_              Keep "14 days" within eight words
  └─ Draft 2    Qwen → score_notice       1.0 >= 1.0 → return the best draft
```

This run used **two drafts and one feedback call**. Each `Score` line below marks one draft. `N=3` allows up to three drafts including the first. If none reaches the threshold, DSPy returns the highest-scoring draft.

```text
Score 0.5/1.0 | Just a friendly reminder that your borrowed books must be returned within 14 days. Thanks for taking care of the library!
Score 1.0/1.0 | Reminder: borrow books for 14 days max.
Selected notice: Reminder: borrow books for 14 days max.
```

A first draft can pass immediately. Refinement applies to this request only. DSPy can cache repeated calls. With DSPy 3.5.0 you may see type warnings from its internal feedback step when it serializes scores and module names.

## Verify

```bash
../../../.venv/bin/python -m pytest -q
../../../.venv/bin/ruff check .
```
