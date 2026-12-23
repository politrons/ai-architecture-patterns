# AI Architecture Patterns

**Explore how AI agents retrieve information, choose tools and pause for human approval.** Run small Python and Java examples, follow the flow diagrams and see how the same patterns work together in larger applications.

[![Python 3.14](https://img.shields.io/badge/Python-3.14-306998)](#running-a-project)
[![Java 17+](https://img.shields.io/badge/Java-17%2B-b54b17)](#java)
[![LangChain](https://img.shields.io/badge/LangChain-17685c)](patterns/rag/)
[![LangGraph](https://img.shields.io/badge/LangGraph-244d64)](patterns/langgraph/)
[![Ollama](https://img.shields.io/badge/Ollama-343e50)](#changing-the-model)
[![LiteLLM](https://img.shields.io/badge/LiteLLM-3956ad)](patterns/litellm/)
[![DSPy](https://img.shields.io/badge/DSPy-784095)](patterns/dspy/)
[![GitHub stars](https://img.shields.io/github/stars/politrons/ai-architecture-patterns?style=flat&label=Stars&color=956300)](https://github.com/politrons/ai-architecture-patterns/stargazers)

[Patterns](#patterns) · [Use cases](#use-cases) · [Java](#java) · [56 flow diagrams](docs/architecture-diagrams.md) · [Setup](#running-a-project) · [Model configuration](#changing-the-model)

## Architecture diagrams

[![Map of AI architecture patterns covering agent workflows, tool use, retrieval, model gateways, evaluation and governance](docs/architecture-overview.svg)](docs/architecture-diagrams.md)

[Browse the diagram index](docs/architecture-diagrams.md) to open an example or its editable SVG. Arrows trace requests, tool calls and data between components.

## Pick a question

| What do you want to find out? | Example | What to watch |
| --- | --- | --- |
| Can an agent find the right policy when two references differ by one digit? | [Hybrid RAG](patterns/rag/hybrid) | LangChain merges keyword and vector results from Elasticsearch to distinguish lost books from lost cards. |
| Can I approve a file write after the API restarts? | [Persisted human approval](patterns/human-in-the-loop/persisted) | LangGraph restores the pending tool call from PostgreSQL before the filesystem agent continues. |
| Can three questions take just two model generations? | [Semantic caching](patterns/litellm/semantic-caching) | LiteLLM reuses a cached answer from Redis when the second question rephrases the first. |

## Patterns

[Python patterns](patterns/) isolate one technique at a time. Many run against local models served by Ollama.

| Project | What it demonstrates | Main stack |
| --- | --- | --- |
| [a2a-agents](patterns/a2a-agents) | Discover agent skills with Agent Cards and delegate tasks | A2A Python SDK, Ollama |
| [multi-agent-orchestrator](patterns/multi-agent-orchestrator) | Orchestrator with filesystem and read-only Gmail workers | FastAPI, FastAgent, Filesystem/Gmail MCP, Ollama or OpenAI via Codex OAuth |
| [human-in-the-loop](patterns/human-in-the-loop) | [Normal](patterns/human-in-the-loop/normal) · Review an email in the terminal | FastAgent, Ollama, Gmail MCP |
| [human-in-the-loop/persisted](patterns/human-in-the-loop/persisted) | Resume an agent's pending file write after a restart | FastAPI, LangChain, Ollama, Filesystem MCP, LangGraph, PostgreSQL |
| [langgraph](patterns/langgraph) | [Conditional routing](patterns/langgraph/conditional-routing), [parallel execution](patterns/langgraph/parallel-execution), [cyclic workflows](patterns/langgraph/cyclic-workflows), [subgraphs](patterns/langgraph/subgraphs), [map-reduce](patterns/langgraph/map-reduce) and [time travel](patterns/langgraph/time-travel) | LangGraph, Ollama, Qwen |
| [rag](patterns/rag) | Agentic RAG with [in-memory](patterns/rag/normal), [persistent](patterns/rag/persisted) and [hybrid](patterns/rag/hybrid) search | Docling, LangChain, Ollama, pgvector, Elasticsearch, BM25, RRF |
| [langfuse](patterns/langfuse) | [Observability](patterns/langfuse/observability) with traces, sessions and feedback · [Prompt management](patterns/langfuse/prompt-management) with live promotion and rollback · [Evaluation](patterns/langfuse/evaluation) with datasets, experiments and scores | Langfuse, LangChain, Ollama |
| [mcp-agents-catalog](patterns/mcp-agents-catalog) | Connect agents to Gmail and other MCP tools, route X requests and research the web | fast-agent, MCP, Ollama, Hugging Face, DSPy |
| [pydantic-ai](patterns/pydantic-ai) | [Structured output](patterns/pydantic-ai/structured-output) · [Dependency injection](patterns/pydantic-ai/dependency-injection) · [Typed tool calling](patterns/pydantic-ai/typed-tool-calling) | Pydantic AI, Ollama, Qwen |
| [dspy](patterns/dspy) | [Prompt optimization](patterns/dspy/prompt-optimization), [LLM as a judge](patterns/dspy/llm-as-a-judge) and [self-refinement](patterns/dspy/self-refinement) | DSPy, Ollama, Qwen, Llama |
| [litellm](patterns/litellm) | [Model routing](patterns/litellm/model-routing), [model fallback](patterns/litellm/model-fallback), [rate limiting](patterns/litellm/rate-limiting), [tag-based routing](patterns/litellm/tag-based-routing), [cost tracking](patterns/litellm/cost-tracking) and [semantic caching](patterns/litellm/semantic-caching) | LiteLLM Proxy, Ollama, RedisVL, Redis |
| [guardrails](patterns/guardrails) | Input and output rails around a LangChain chain | NeMo Guardrails, LangChain, Ollama |

## Use cases

These [applications](use-cases/) combine several patterns in one workflow.

| Project | What it demonstrates | Main stack |
| --- | --- | --- |
| [governed-decision-support](use-cases/governed-decision-support) | Screen for PII, retrieve evidence, request human approval and audit decisions with HMAC | FastAPI, LangGraph, Ollama |
| [confidence-router](use-cases/confidence-router) | Router that picks an agent by classification and a confidence threshold | FastAPI, OpenJev (MLX 4-bit), Ollama |
| [coding-agent](use-cases/coding-agent) | Plan, code and run commands with project memory and a VS Code extension | fast-agent, MCP servers, Ollama |
| [tool-use-code-assistant](use-cases/tool-use-code-assistant) | Chat assistant with filesystem tools in a sandbox | Python, Ollama |
| [prompt-optimization-dspy](use-cases/prompt-optimization-dspy) | Prompt optimization without fine-tuning, registered and served on Databricks | DSPy (MIPROv2), Unity Catalog, Model Serving |
| [library-agent-stack](use-cases/library-agent-stack) | Three parallel library agents with versioned prompts, tracing, model fallback and token costs | FastAPI, LangGraph, LangChain, Langfuse, LiteLLM, Ollama |
| [resilient-structured-output](use-cases/resilient-structured-output) | Model fallback with the same validated Customer schema for Llama and Qwen | LiteLLM, Pydantic AI, Ollama |
| [adversarial-testing](use-cases/adversarial-testing) | Adversarial evaluation of the same bot with and without guardrails | Promptfoo, NeMo Guardrails, Ollama |
| [autonomous-event-agent](use-cases/autonomous-event-agent) | Background agent that watches Kafka and sends incident email | fast-agent, Kafka and Mail MCP, Loki |

## Java

Explore [all six Java examples](java/) or compare the Python patterns with their Java counterparts.

| Area | Java examples |
| --- | --- |
| Agent communication | [A2A delegation](java/a2a-protocol) · [Federated MCP orchestration](java/federation-mcp-orchestrator) |
| Retrieval and events | [Agentic RAG](java/agentic-rag-workflow) · [Kafka agent](java/kafka-llm-agent) |
| Spring AI tools | [GitHub MCP](java/spring-github-mcp-agent) · [Cloudflare MCP](java/spring-cloudflare-mcp-agent) |

## Running a project

For a single example, follow the instructions in its README. For the full Python setup, install `uv`, Node.js 22.22+ and npm. Run the following commands from the repository root.

**The setup script rebuilds the shared Python 3.14 environment in `.venv`.** It also installs Node dependencies and creates any missing `.env` files. To download the Ollama models too, replace the first command with `PULL_MODELS=1 scripts/setup_all.sh`.

```bash
scripts/setup_all.sh
source .venv/bin/activate
```

To update just Python packages in an existing environment, run from the repository root.

```bash
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-local.txt
uv pip check --python .venv/bin/python
```

Run each project from its own directory, for example `cd patterns/rag/normal` or `cd use-cases/coding-agent`. Follow its README. Both [human-in-the-loop examples](patterns/human-in-the-loop/README.md) use the same root interpreter.

- The optional [Codex backend](patterns/multi-agent-orchestrator/README.md#openai-via-codex) and OpenJev model server require conflicting package versions. `uv run` isolates their dependencies temporarily. Keep the root interpreter selected in the IDE.
- Modules with an `.env.example` keep their own local `.env` file. Git ignores these files.
- `confidence-router` downloads its optional MLX model with
  `bash use-cases/confidence-router/scripts/setup_openjev.sh` (about 15 GB, Apple Silicon).
- With JDK 17+ and Maven installed, run the Java tests with `cd java && mvn -q test`.
- In PyCharm, use `.venv/bin/python` as the project interpreter.

## Changing the model

Switching from a local model to a hosted one depends on how the example calls the model.

| How the module calls the model | Modules | What a model change needs |
| --- | --- | --- |
| OpenAI-compatible endpoint (fast-agent `generic.*`) or DSPy/LiteLLM model string | coding-agent, multi-agent-orchestrator, human-in-the-loop/normal, mcp-agents-catalog (the six `mcp_*_agent` plus `mcp_gmail_assistant`), autonomous-event-agent, dspy, prompt-optimization-dspy | Configuration only: base URL, model name, key |
| LiteLLM Proxy via LangChain | library-agent-stack | Edit the three aliases or shared fallback in [config.yaml](use-cases/library-agent-stack/config.yaml) |
| LiteLLM Proxy via Pydantic AI | resilient-structured-output | Change the primary or fallback in [config.yaml](use-cases/resilient-structured-output/config.yaml) |
| Pydantic AI `OllamaModel` | pydantic-ai | Change the model and provider passed to `Agent` |
| Framework abstraction (LangChain `ChatOllama`, Spring AI Ollama starter) | guardrails, adversarial-testing, human-in-the-loop/persisted, rag, langfuse/observability, java Spring AI modules | Swap the chat model class or starter |
| Ollama SDK or native API (`/api/chat`, `/api/generate`) | langgraph, langfuse/prompt-management, langfuse/evaluation, governed-decision-support, a2a-agents, tool-use-code-assistant, confidence-router (agents), java a2a-protocol, kafka-llm-agent, agentic-rag-workflow | Code change in the client |
| Model loaded in-process with Hugging Face `transformers` | mcp-agents-catalog: mcp_x_assistant, mcp_web_research_rag | Code change to call a served model |

Module 4 of the training plan covers gateway resilience and moving the examples behind a shared gateway so that model changes only require configuration.
