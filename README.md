# AI_Architect

One repository with the AI architecture patterns built so far. Every module runs on
its own, with its own dependencies and README, and uses local models (Ollama, MLX or
Hugging Face) so nothing needs paid infrastructure.

The flagship module is `modules/governed-decision-support`. The training plan uses it
as the base to make the patterns production-ready.

## Modules

| Module | Pattern | Main stack | Moved from |
| --- | --- | --- | --- |
| [governed-decision-support](modules/governed-decision-support) | Governed decision support: PII gate, distributed hybrid RAG, human-in-the-loop approval, HMAC audit | FastAPI, LangGraph, Ollama | `LangGraph_Rag_Human_review` |
| [a2a-agents](modules/a2a-agents) | Agent-to-agent protocol: Agent Cards, skill routing, delegation | A2A Python SDK, Ollama | `A2AFeature` |
| [confidence-router](modules/confidence-router) | Router that picks an agent by classification and a confidence threshold | FastAPI, OpenJev (MLX 4-bit), Ollama | `JEV_Feature` |
| [multi-agent-orchestrator](modules/multi-agent-orchestrator) | Orchestrator with worker agents (filesystem, Gmail) | Python, Gmail MCP, Ollama | `GenAIAgentOrchestrator` |
| [coding-agent](modules/coding-agent) | Planner, coder and terminal chain with project memory; VS Code extension | fast-agent, MCP servers, Ollama | `agent_smith_coding` |
| [tool-use-code-assistant](modules/tool-use-code-assistant) | Chat assistant with filesystem tools in a sandbox | Python, Ollama | `GenAICode` |
| [mcp-agents-catalog](modules/mcp-agents-catalog) | One agent per MCP server: browser, filesystem, git, GitHub, memory, sequential thinking | fast-agent, MCP | `Dive-into-Python/com/politrons/ai` |
| [mcp-gmail-assistant](modules/mcp-gmail-assistant) | Email assistant over MCP with RAG and DSPy-optimized prompts | Gmail MCP, Hugging Face, DSPy | `GenAIGmail` |
| [mcp-x-assistant](modules/mcp-x-assistant) | X (Twitter) assistant over MCP with a local router | X MCP, Hugging Face | `GenAIX` |
| [mcp-web-research-rag](modules/mcp-web-research-rag) | Web research over MCP with TF-IDF RAG and DSPy | Firecrawl MCP, Hugging Face, DSPy | `GenAIBrowser` |
| [prompt-optimization-dspy](modules/prompt-optimization-dspy) | Prompt optimization without fine-tuning, registered and served on Databricks | DSPy (MIPROv2), Unity Catalog, Model Serving | `DSPyPOC` |
| [guardrails](modules/guardrails) | Input and output rails around a LangChain chain | NeMo Guardrails, LangChain, Ollama | `Guardrails` |
| [adversarial-testing](modules/adversarial-testing) | Adversarial evaluation of the same bot with and without guardrails | Promptfoo, NeMo Guardrails, Ollama | `AdversarialTesting` |
| [autonomous-event-agent](modules/autonomous-event-agent) | Background agent that watches Kafka and sends incident email | fast-agent, Kafka and Mail MCP, Loki | `KafkaWatchmen` |
| [java](java) | The same kind of patterns in a Spring stack: A2A, agentic RAG, Kafka agent, MCP agents, federated orchestration | Java, Maven, Spring AI | `AIJavaPatterns` |

## Running a module

1. `cd modules/<module>` (or `cd java/<module>`).
2. Follow that module's README: it creates its own virtual environment, installs its
   dependencies and explains its `.env`.
3. Start Ollama and pull the models the README lists.

Each module keeps its own `.env` (ignored by git); copy `.env.example` when it has one.
`node_modules`, virtual environments and model weights are not part of the repository:
the module README installs or downloads them. `confidence-router` downloads its model
with `scripts/setup_openjev.sh`.

## Changing the model

The goal is that the same code runs with a local model or a hosted one by changing
configuration only. Today that depends on how each module calls the model:

| How the module calls the model | Modules | What a model change needs |
| --- | --- | --- |
| OpenAI-compatible endpoint (fast-agent `generic.*`) or DSPy/LiteLLM model string | coding-agent, mcp-agents-catalog, autonomous-event-agent, prompt-optimization-dspy | Configuration only: base URL, model name, key |
| Framework abstraction (LangChain `ChatOllama`, Spring AI Ollama starter) | guardrails, adversarial-testing, java Spring AI modules | Swap the chat model class or starter |
| Own client for the Ollama native API (`/api/chat`, `/api/generate`) | governed-decision-support, a2a-agents, multi-agent-orchestrator, tool-use-code-assistant, confidence-router (agents), java a2a-protocol, kafka-llm-agent, agentic-rag-workflow | Code change in the client |
| Model loaded in-process with Hugging Face `transformers` | mcp-gmail-assistant, mcp-x-assistant, mcp-web-research-rag | Code change to call a served model |

Moving every module to the first row, behind one shared gateway, is part of the
training plan (module 4: gateway and resilience).

## Origin

The modules were copied on 2026-12-08 from the original project folders, including
their uncommitted changes. Each original folder keeps its own git history and is left
unchanged; the previous `AI_Architect` folder is kept as `AI_Architect_backup_2026-10-14`.
