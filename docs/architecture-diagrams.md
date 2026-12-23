# Architecture flow diagrams

One editable, standalone SVG for every Python module, Java pattern, individual MCP example, and the VS Code integration. Diagrams describe implemented paths, not a proposed production deployment.

Boxes name the responsibility and technology; arrows name HTTP, MCP stdio, Kafka, or local data flow where relevant. Larger workflows use higher-level boxes; focused patterns expose their decision branches. Dashed links represent configuration or supporting dependencies, not extra workflow steps.

Existing detailed diagrams are preserved. Kafka Watchmen also includes a matching PNG for Azure DevOps Markdown.

| Module / example | Flow | Diagram |
| --- | --- | --- |
| [use-cases/governed-decision-support](../use-cases/governed-decision-support/README.md) | Python · Governed decision support | [SVG](../use-cases/governed-decision-support/docs/architecture-flow.svg) |
| [patterns/a2a-agents](../patterns/a2a-agents/README.md) | Python · A2A skill-based delegation | [SVG](../patterns/a2a-agents/docs/architecture-flow.svg) |
| [use-cases/confidence-router](../use-cases/confidence-router/README.md) | Python · Confidence-gated agent routing | [SVG](../use-cases/confidence-router/docs/architecture-flow.svg) |
| [patterns/multi-agent-orchestrator](../patterns/multi-agent-orchestrator/README.md) | Python · Local multi-agent orchestration | [SVG](../patterns/multi-agent-orchestrator/docs/architecture-flow.svg) |
| [patterns/human-in-the-loop/normal](../patterns/human-in-the-loop/normal/README.md) | Python · Terminal approval before sending email | [SVG](../patterns/human-in-the-loop/normal/docs/architecture-flow.svg) |
| [patterns/human-in-the-loop/persisted](../patterns/human-in-the-loop/persisted/README.md) | Python · Persisted LangChain approval before Filesystem MCP | [SVG](../patterns/human-in-the-loop/persisted/docs/architecture-flow.svg) |
| [patterns/langgraph/conditional-routing](../patterns/langgraph/conditional-routing/README.md) | LangGraph conditional routing with local Qwen | [SVG](../patterns/langgraph/conditional-routing/docs/architecture-flow.svg) |
| [patterns/langgraph/parallel-execution](../patterns/langgraph/parallel-execution/README.md) | LangGraph fan-out and fan-in with two local Qwen translations | [SVG](../patterns/langgraph/parallel-execution/docs/architecture-flow.svg) |
| [patterns/langgraph/cyclic-workflows](../patterns/langgraph/cyclic-workflows/README.md) | LangGraph revises a notice with Qwen until no updates remain | [SVG](../patterns/langgraph/cyclic-workflows/docs/architecture-flow.svg) |
| [patterns/langgraph/subgraphs](../patterns/langgraph/subgraphs/README.md) | A parent graph uses a compiled translation workflow as one node. | [SVG](../patterns/langgraph/subgraphs/docs/architecture-flow.svg) |
| [patterns/langgraph/map-reduce](../patterns/langgraph/map-reduce/README.md) | Send one task per notice and merge the summaries into a digest. | [SVG](../patterns/langgraph/map-reduce/docs/architecture-flow.svg) |
| [patterns/langgraph/time-travel](../patterns/langgraph/time-travel/README.md) | Fork a checkpoint and rerun only the last step with a different closing time. | [SVG](../patterns/langgraph/time-travel/docs/architecture-flow.svg) |
| [patterns/rag/normal](../patterns/rag/normal/README.md) | Python · Agentic RAG in memory | [SVG](../patterns/rag/normal/docs/architecture-flow.svg) |
| [patterns/rag/persisted](../patterns/rag/persisted/README.md) | Python · Agentic RAG with pgvector | [SVG](../patterns/rag/persisted/docs/architecture-flow.svg) |
| [patterns/rag/hybrid](../patterns/rag/hybrid/README.md) | Python · Agentic RAG with Elasticsearch and rank fusion | [SVG](../patterns/rag/hybrid/docs/architecture-flow.svg) |
| [patterns/pydantic-ai/structured-output](../patterns/pydantic-ai/structured-output/README.md) | Pydantic AI validates Qwen output and retries on errors | [SVG](../patterns/pydantic-ai/structured-output/docs/architecture-flow.svg) |
| [patterns/pydantic-ai/dependency-injection](../patterns/pydantic-ai/dependency-injection/README.md) | Pydantic AI injects a different library service into each run | [SVG](../patterns/pydantic-ai/dependency-injection/docs/architecture-flow.svg) |
| [patterns/pydantic-ai/typed-tool-calling](../patterns/pydantic-ai/typed-tool-calling/README.md) | Qwen chooses a library tool and Pydantic AI validates its arguments | [SVG](../patterns/pydantic-ai/typed-tool-calling/docs/architecture-flow.svg) |
| [patterns/dspy/prompt-optimization](../patterns/dspy/prompt-optimization/README.md) | DSPy instruction optimization with Ollama | [SVG](../patterns/dspy/prompt-optimization/docs/architecture-flow.svg) |
| [patterns/dspy/llm-as-a-judge](../patterns/dspy/llm-as-a-judge/README.md) | DSPy evaluation of a RAG answer | [SVG](../patterns/dspy/llm-as-a-judge/docs/architecture-flow.svg) |
| [patterns/dspy/self-refinement](../patterns/dspy/self-refinement/README.md) | DSPy feedback and retries with local Qwen | [SVG](../patterns/dspy/self-refinement/docs/architecture-flow.svg) |
| [patterns/litellm/model-routing](../patterns/litellm/model-routing/README.md) | LiteLLM model routing with Ollama | [SVG](../patterns/litellm/model-routing/docs/architecture-flow.svg) |
| [patterns/litellm/model-fallback](../patterns/litellm/model-fallback/README.md) | LiteLLM model fallback with Ollama | [SVG](../patterns/litellm/model-fallback/docs/architecture-flow.svg) |
| [patterns/litellm/rate-limiting](../patterns/litellm/rate-limiting/README.md) | LiteLLM rate limiting with Ollama | [SVG](../patterns/litellm/rate-limiting/docs/architecture-flow.svg) |
| [patterns/litellm/tag-based-routing](../patterns/litellm/tag-based-routing/README.md) | LiteLLM routing by HTTP header | [SVG](../patterns/litellm/tag-based-routing/docs/architecture-flow.svg) |
| [patterns/litellm/cost-tracking](../patterns/litellm/cost-tracking/README.md) | LiteLLM cost tracking with a success callback | [SVG](../patterns/litellm/cost-tracking/docs/architecture-flow.svg) |
| [patterns/litellm/semantic-caching](../patterns/litellm/semantic-caching/README.md) | LiteLLM semantic caching with Nomic, RedisVL and Redis | [SVG](../patterns/litellm/semantic-caching/docs/architecture-flow.svg) |
| [patterns/langfuse/observability](../patterns/langfuse/observability/README.md) | LangChain agent tracing | [SVG](../patterns/langfuse/observability/docs/trace.svg) |
| [patterns/langfuse/observability](../patterns/langfuse/observability/README.md) | Langfuse sessions and feedback | [SVG](../patterns/langfuse/observability/docs/architecture-flow.svg) |
| [patterns/langfuse/prompt-management](../patterns/langfuse/prompt-management/README.md) | Langfuse prompt versions, promotion and rollback with Ollama | [SVG](../patterns/langfuse/prompt-management/docs/architecture-flow.svg) |
| [patterns/langfuse/evaluation](../patterns/langfuse/evaluation/README.md) | Langfuse dataset experiment with local Qwen and exact-match scores | [SVG](../patterns/langfuse/evaluation/docs/architecture-flow.svg) |
| [use-cases/tool-use-code-assistant](../use-cases/tool-use-code-assistant/README.md) | Python · Sandboxed tool-use loop | [SVG](../use-cases/tool-use-code-assistant/docs/architecture-flow.svg) |
| [use-cases/coding-agent](../use-cases/coding-agent/README.md) | Python · Single-pass coding agent workflow | [SVG](../use-cases/coding-agent/docs/architecture-flow.svg) |
| [use-cases/coding-agent/vscode-extension](../use-cases/coding-agent/vscode-extension/README.md) | TypeScript + Python · VS Code agent bridge | [SVG](../use-cases/coding-agent/vscode-extension/docs/architecture-flow.svg) |
| [patterns/guardrails](../patterns/guardrails/README.md) | Python · Input and output guardrails | [SVG](../patterns/guardrails/docs/architecture-flow.svg) |
| [use-cases/library-agent-stack](../use-cases/library-agent-stack/README.md) | Parallel LangChain agents with Langfuse prompts, tracing and LiteLLM fallback | [SVG](../use-cases/library-agent-stack/docs/architecture-flow.svg) |
| [use-cases/resilient-structured-output](../use-cases/resilient-structured-output/README.md) | Model fallback with LiteLLM and structured output validation with Pydantic AI | [SVG](../use-cases/resilient-structured-output/docs/architecture-flow.svg) |
| [use-cases/adversarial-testing](../use-cases/adversarial-testing/README.md) | Python + Node.js · Adversarial evaluation | [SVG](../use-cases/adversarial-testing/docs/architecture-flow.svg) |
| [use-cases/autonomous-event-agent](../use-cases/autonomous-event-agent/README.md) | Python · Autonomous Kafka incident monitoring | [SVG](../use-cases/autonomous-event-agent/docs/architecture-flow.svg) |
| [use-cases/prompt-optimization-dspy](../use-cases/prompt-optimization-dspy/README.md) | Python · Prompt optimization and model serving | [SVG](../use-cases/prompt-optimization-dspy/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog](../patterns/mcp-agents-catalog/README.md) | Python · MCP capability catalog | [SVG](../patterns/mcp-agents-catalog/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_browser_agent](../patterns/mcp-agents-catalog/mcp_browser_agent/README.md) | Python · Browser MCP agent | [SVG](../patterns/mcp-agents-catalog/mcp_browser_agent/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_filesystem_agent](../patterns/mcp-agents-catalog/mcp_filesystem_agent/README.md) | Python · Filesystem MCP agent | [SVG](../patterns/mcp-agents-catalog/mcp_filesystem_agent/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_git_agent](../patterns/mcp-agents-catalog/mcp_git_agent/README.md) | Python · File-to-Git MCP workflow | [SVG](../patterns/mcp-agents-catalog/mcp_git_agent/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_github_agent](../patterns/mcp-agents-catalog/mcp_github_agent/README.md) | Python · GitHub MCP agent | [SVG](../patterns/mcp-agents-catalog/mcp_github_agent/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_memory_agent](../patterns/mcp-agents-catalog/mcp_memory_agent/README.md) | Python · Persistent memory MCP agent | [SVG](../patterns/mcp-agents-catalog/mcp_memory_agent/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_sequential_thinking_agent](../patterns/mcp-agents-catalog/mcp_sequential_thinking_agent/README.md) | Python · Sequential-thinking MCP agent | [SVG](../patterns/mcp-agents-catalog/mcp_sequential_thinking_agent/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_gmail_assistant](../patterns/mcp-agents-catalog/mcp_gmail_assistant/README.md) | Python · FastAgent Gmail MCP assistant | [SVG](../patterns/mcp-agents-catalog/mcp_gmail_assistant/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_x_assistant](../patterns/mcp-agents-catalog/mcp_x_assistant/README.md) | Python · Intent-routed X MCP assistant | [SVG](../patterns/mcp-agents-catalog/mcp_x_assistant/docs/architecture-flow.svg) |
| [patterns/mcp-agents-catalog/mcp_web_research_rag](../patterns/mcp-agents-catalog/mcp_web_research_rag/README.md) | Python · Web research with MCP and RAG | [SVG](../patterns/mcp-agents-catalog/mcp_web_research_rag/docs/architecture-flow.svg) |
| [java/a2a-protocol](../java/a2a-protocol/README.md) | Java · A2A domain-based delegation | [SVG](../java/a2a-protocol/docs/architecture-flow.svg) |
| [java/agentic-rag-workflow](../java/agentic-rag-workflow/README.md) | Java · Evidence-grounded RAG workflow | [SVG](../java/agentic-rag-workflow/docs/architecture-flow.svg) |
| [java/kafka-llm-agent](../java/kafka-llm-agent/README.md) | Java · Event-driven LLM enrichment | [SVG](../java/kafka-llm-agent/docs/architecture-flow.svg) |
| [java/spring-github-mcp-agent](../java/spring-github-mcp-agent/README.md) | Java · Spring AI GitHub tool-use agent | [SVG](../java/spring-github-mcp-agent/docs/architecture-flow.svg) |
| [java/spring-cloudflare-mcp-agent](../java/spring-cloudflare-mcp-agent/README.md) | Java · Remote Cloudflare MCP agent | [SVG](../java/spring-cloudflare-mcp-agent/docs/architecture-flow.svg) |
| [java/federation-mcp-orchestrator](../java/federation-mcp-orchestrator/README.md) | Java · Federated MCP agent orchestration | [SVG](../java/federation-mcp-orchestrator/docs/architecture-flow.svg) |
