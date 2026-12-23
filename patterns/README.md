# Patterns

Small examples that isolate one technique or framework. See the [shared setup](../README.md#running-a-project).

| Project | What it demonstrates | Main stack |
| --- | --- | --- |
| [a2a-agents](a2a-agents) | Agent-to-agent protocol: Agent Cards, skill routing, delegation | A2A Python SDK, Ollama |
| [multi-agent-orchestrator](multi-agent-orchestrator) | Orchestrator with filesystem and read-only Gmail workers | FastAPI, FastAgent, Filesystem/Gmail MCP, Ollama or OpenAI via Codex OAuth |
| [human-in-the-loop](human-in-the-loop) | [Normal](human-in-the-loop/normal) · Review an email in the terminal | FastAgent, Ollama, Gmail MCP |
| [human-in-the-loop/persisted](human-in-the-loop/persisted) | Resume an agent's pending file write after a restart | FastAPI, LangChain, Ollama, Filesystem MCP, LangGraph, PostgreSQL |
| [langgraph](langgraph) | [Conditional routing](langgraph/conditional-routing), [parallel execution](langgraph/parallel-execution), [cyclic workflows](langgraph/cyclic-workflows), [subgraphs](langgraph/subgraphs), [map-reduce](langgraph/map-reduce) and [time travel](langgraph/time-travel) | LangGraph, Ollama, Qwen |
| [rag](rag) | Agentic RAG with [in-memory](rag/normal), [persistent](rag/persisted) and [hybrid](rag/hybrid) search | Docling, LangChain, Ollama, pgvector, Elasticsearch, BM25, RRF |
| [langfuse](langfuse) | [Observability](langfuse/observability) with traces, sessions and feedback · [Prompt management](langfuse/prompt-management) with live promotion and rollback · [Evaluation](langfuse/evaluation) with datasets, experiments and scores | Langfuse, LangChain, Ollama |
| [mcp-agents-catalog](mcp-agents-catalog) | Framework-based MCP agents, including Gmail; additional X intent routing and web research RAG examples | fast-agent, MCP, Ollama, Hugging Face, DSPy |
| [pydantic-ai](pydantic-ai) | [Structured output](pydantic-ai/structured-output) · [Dependency injection](pydantic-ai/dependency-injection) · [Typed tool calling](pydantic-ai/typed-tool-calling) | Pydantic AI, Ollama, Qwen |
| [dspy](dspy) | [Prompt optimization](dspy/prompt-optimization), [LLM as a judge](dspy/llm-as-a-judge) and [self-refinement](dspy/self-refinement) | DSPy, Ollama, Qwen, Llama |
| [litellm](litellm) | [Model routing](litellm/model-routing), [model fallback](litellm/model-fallback), [rate limiting](litellm/rate-limiting), [tag-based routing](litellm/tag-based-routing), [cost tracking](litellm/cost-tracking) and [semantic caching](litellm/semantic-caching) | LiteLLM Proxy, Ollama, RedisVL, Redis |
| [guardrails](guardrails) | Input and output rails around a LangChain chain | NeMo Guardrails, LangChain, Ollama |
