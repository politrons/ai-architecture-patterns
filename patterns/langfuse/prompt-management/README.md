# Prompt management with Langfuse and Ollama

Change the language of a running library assistant by moving the `production` label in Langfuse. [The Python application](src/library_prompts.py) reads the active instructions before each question and calls the same local Qwen model every time.

![Langfuse resolves the production label before each question and the CLI displays the version and answer](docs/architecture-flow.svg)

## Full flow from prompt to answer

```text
       CLI starts → create library-assistant only if missing
                              │
                              ▼
             "How long can I borrow a book?"
                              │
                              ▼
                  Langfuse SDK · get_prompt
                label="production", cache TTL=0
                              │
                              ▼
                  Langfuse resolves the label
                   ┌──────────┴──────────┐
                   ▼                     ▼
              v1 · English          v2 · Spanish
                   └──────────┬──────────┘
                              ▼
                prompt.compile(branch="Central")
                   {{branch}} becomes Central
                              │
                              ▼
                    Ollama · Qwen 3.5
             system = compiled instructions
             user   = original question
                              │
                              ▼
                Print version and answer
               Wait for the next question
```

## Run

[Configure Langfuse and Ollama](../README.md#set-up-once) once. From the repository root, run

```bash
cd patterns/langfuse/prompt-management
../../../.venv/bin/python src/library_prompts.py
```

On first launch the SDK creates two text prompt versions in the configured project. Both contain the same library policies. Later launches keep your edits and labels. If you already have a `library-assistant` text prompt, make sure one version carries `production`.

## Promote and roll back without restarting

Keep the CLI open. In [local Langfuse](http://localhost:3000), open the **Library agent** project and select **Prompts → library-assistant**. Ask **How long can I borrow a book?** after each step.

| Step | Action in Langfuse | Example output |
| --- | --- | --- |
| 1 | Leave `production` on v1. | `library-assistant v1 [production] \| Books can be borrowed for 14 days.` |
| 2 | Select v2, initially marked `staging`, and assign it the `production` label. | `library-assistant v2 [production] \| Los préstamos de libros duran 14 días.` |
| 3 | Assign `production` back to v1. | `library-assistant v1 [production] \| Books can be borrowed for 14 days.` |

The version number shows which template Langfuse served even when Qwen changes the wording. A new version gets the `latest` label automatically. This CLI follows `production`, so you can edit a candidate before promoting it.

## What makes the change visible?

- `get_prompt()` runs inside `ask()`. Setting `cache_ttl_seconds=0` makes every question fetch the active version immediately. This adds one Langfuse request per question.
- `compile()` fills in the branch name locally. Ollama receives the instructions and the question in separate messages.
- Langfuse stores the versions. Switching labels leaves the model, code and running Python process unchanged.

## Verify

Run `../../../.venv/bin/python -m pytest -q` from this directory. The test promotes and rolls back a separate temporary prompt, then removes it. Your demo labels stay unchanged.
