# DSPy

[01 · Prompt optimization](prompt-optimization/README.md) uses local Qwen to classify library questions. DSPy proposes instructions, selects one on validation examples and reuses it for interactive questions. An optional test compares accuracy on unseen questions.

[02 · LLM as a judge](llm-as-a-judge/README.md) uses Qwen to review a library answer from Llama for relevance, accuracy and groundedness.

[03 · Self-refinement](self-refinement/README.md) uses `dspy.Refine` to improve one draft at inference time using feedback from the same model.

The [Databricks example](../../use-cases/prompt-optimization-dspy/README.md) covers a separate deployment workflow.
