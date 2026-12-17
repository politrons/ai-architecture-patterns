# AI Architecture Patterns

One repository with the AI architecture patterns built so far. Each module has its own README and can run locally with Ollama, MLX or Hugging Face.

The flagship module is `modules/governed-decision-support`. The training plan uses it
as the base to make the patterns production-ready.

## Architecture diagrams

[Browse all 34 architecture flow diagrams](docs/architecture-diagrams.md). Every module README embeds its editable SVG with technology and transport labels.

## Modules

| Module | Pattern | Main stack |
| --- | --- | --- |
| [governed-decision-support](modules/governed-decision-support) | Governed decision support: PII gate, distributed hybrid RAG, human-in-the-loop approval, HMAC audit | FastAPI, LangGraph, Ollama |
| [a2a-agents](modules/a2a-agents) | Agent-to-agent protocol: Agent Cards, skill routing, delegation | A2A Python SDK, Ollama |
| [confidence-router](modules/confidence-router) | Router that picks an agent by classification and a confidence threshold | FastAPI, OpenJev (MLX 4-bit), Ollama |
| [multi-agent-orchestrator](modules/multi-agent-orchestrator) | Orchestrator with filesystem and read-only Gmail workers | FastAPI, FastAgent, Filesystem/Gmail MCP, Ollama or OpenAI via Codex OAuth |
| [human-in-the-loop](modules/human-in-the-loop) | [Normal](modules/human-in-the-loop/normal) · Review an email in the terminal | FastAgent, Ollama, Gmail MCP |
| [human-in-the-loop/persisted](modules/human-in-the-loop/persisted) | Resume an agent's pending file write after a restart | FastAPI, LangChain, Ollama, Filesystem MCP, LangGraph, PostgreSQL |
| [rag](modules/rag) | Agentic RAG with [in-memory](modules/rag/normal), [persistent](modules/rag/persisted) and [hybrid](modules/rag/hybrid) search | Docling, LangChain, Ollama, pgvector, Elasticsearch, BM25, RRF |
| [observability](modules/observability) | [Langfuse](modules/observability/langfuse) traces, sessions and user feedback for one library agent | Langfuse, LangChain, Ollama |
| [coding-agent](modules/coding-agent) | Planner, coder and terminal chain with project memory; VS Code extension | fast-agent, MCP servers, Ollama |
| [tool-use-code-assistant](modules/tool-use-code-assistant) | Chat assistant with filesystem tools in a sandbox | Python, Ollama |
| [mcp-agents-catalog](modules/mcp-agents-catalog) | Framework-based MCP agents, including Gmail; additional X intent routing and web research RAG examples | fast-agent, MCP, Ollama, Hugging Face, DSPy |
| [prompt-optimization-dspy](modules/prompt-optimization-dspy) | Prompt optimization without fine-tuning, registered and served on Databricks | DSPy (MIPROv2), Unity Catalog, Model Serving |
| [guardrails](modules/guardrails) | Input and output rails around a LangChain chain | NeMo Guardrails, LangChain, Ollama |
| [adversarial-testing](modules/adversarial-testing) | Adversarial evaluation of the same bot with and without guardrails | Promptfoo, NeMo Guardrails, Ollama |
| [autonomous-event-agent](modules/autonomous-event-agent) | Background agent that watches Kafka and sends incident email | fast-agent, Kafka and Mail MCP, Loki |
| [java](java) | The same kind of patterns in a Spring stack: A2A, agentic RAG, Kafka agent, MCP agents, federated orchestration | Java, Maven, Spring AI |

## Running a module

Python modules use the shared environment in `.venv` at the repository root (Python 3.14),
built from `requirements.txt` (third-party packages) and `requirements-local.txt` (the
repository's own packages, in editable mode). Install everything once (requires `uv` and Node 22.22+):

```bash
scripts/setup_all.sh                  # rebuild .venv, install Node dependencies and create missing .env files
PULL_MODELS=1 scripts/setup_all.sh    # also pull the Ollama models
source .venv/bin/activate
```

To update just Python packages in an existing environment, run from the repository root.

```bash
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-local.txt
uv pip check --python .venv/bin/python
```

Then run a module from its own folder: `cd modules/<module>` and use the commands in its
README. Both [human-in-the-loop examples](modules/human-in-the-loop/README.md) use the same root interpreter.

- The optional [Codex backend](modules/multi-agent-orchestrator/README.md#openai-via-codex) and OpenJev model server require conflicting package versions. `uv run` isolates their dependencies temporarily. Keep the root interpreter selected in the IDE.
- Each module keeps its own `.env` (ignored by git); the setup creates it from
  `.env.example` when it is missing.
- `confidence-router` downloads its optional MLX model with
  `bash modules/confidence-router/scripts/setup_openjev.sh` (about 15 GB, Apple Silicon).
- The Java modules need JDK 17+ and Maven: `cd java && mvn -q test`.
- In PyCharm, use `.venv/bin/python` as the project interpreter.

## Changing the model

The goal is that the same code runs with a local model or a hosted one by changing
configuration only. Today that depends on how each module calls the model:

| How the module calls the model | Modules | What a model change needs |
| --- | --- | --- |
| OpenAI-compatible endpoint (fast-agent `generic.*`) or DSPy/LiteLLM model string | coding-agent, multi-agent-orchestrator, human-in-the-loop/normal, mcp-agents-catalog (the six `mcp_*_agent` plus `mcp_gmail_assistant`), autonomous-event-agent, prompt-optimization-dspy | Configuration only: base URL, model name, key |
| Framework abstraction (LangChain `ChatOllama`, Spring AI Ollama starter) | guardrails, adversarial-testing, human-in-the-loop/persisted, rag, observability, java Spring AI modules | Swap the chat model class or starter |
| Own client for the Ollama native API (`/api/chat`, `/api/generate`) | governed-decision-support, a2a-agents, tool-use-code-assistant, confidence-router (agents), java a2a-protocol, kafka-llm-agent, agentic-rag-workflow | Code change in the client |
| Model loaded in-process with Hugging Face `transformers` | mcp-agents-catalog: mcp_x_assistant, mcp_web_research_rag | Code change to call a served model |

Moving every module to the first row, behind one shared gateway, is part of the
training plan (module 4: gateway and resilience).

## Origin

The modules were copied on 2026-12-08 from the original project folders, including
their uncommitted changes. Each original folder keeps its own git history and is left
unchanged; the previous `AI_Architect` folder is kept as `AI_Architect_backup_2026-10-14`.
