# Use cases

Applications that combine several patterns in one workflow. See the [shared setup](../README.md#running-a-project).

| Project | What it demonstrates | Main stack |
| --- | --- | --- |
| [governed-decision-support](governed-decision-support) | Governed decision support: PII gate, distributed hybrid RAG, human-in-the-loop approval, HMAC audit | FastAPI, LangGraph, Ollama |
| [confidence-router](confidence-router) | Router that picks an agent by classification and a confidence threshold | FastAPI, OpenJev (MLX 4-bit), Ollama |
| [coding-agent](coding-agent) | Planner, coder and terminal chain with project memory; VS Code extension | fast-agent, MCP servers, Ollama |
| [tool-use-code-assistant](tool-use-code-assistant) | Chat assistant with filesystem tools in a sandbox | Python, Ollama |
| [prompt-optimization-dspy](prompt-optimization-dspy) | Prompt optimization without fine-tuning, registered and served on Databricks | DSPy (MIPROv2), Unity Catalog, Model Serving |
| [library-agent-stack](library-agent-stack) | Three parallel library agents with versioned prompts, tracing, model fallback and token costs | FastAPI, LangGraph, LangChain, Langfuse, LiteLLM, Ollama |
| [resilient-structured-output](resilient-structured-output) | Model fallback with the same validated Customer schema for Llama and Qwen | LiteLLM, Pydantic AI, Ollama |
| [adversarial-testing](adversarial-testing) | Adversarial evaluation of the same bot with and without guardrails | Promptfoo, NeMo Guardrails, Ollama |
| [autonomous-event-agent](autonomous-event-agent) | Background agent that watches Kafka and sends incident email | fast-agent, Kafka and Mail MCP, Loki |
