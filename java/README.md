# AIJavaPatterns

Java examples and patterns for AI applications.

## Modules

- `a2a-protocol`: A2A Java SDK + Ollama PoC with two local agents that route and delegate requests.
- `agentic-rag-workflow`: Ollama-backed RAG workflow with retrieval, grounded prompts, and citations.
- `kafka-llm-agent`: Ollama-backed Kafka consumer/producer agent that enriches support-ticket events.
- `spring-github-mcp-agent`: Spring Boot + Spring AI MCP client that connects to GitHub's official MCP server and answers repository questions with Ollama.
- `spring-cloudflare-mcp-agent`: Spring Boot + Spring AI MCP client that connects to Cloudflare MCP servers and answers Cloudflare site and account questions with Ollama.
- `federation-mcp-orchestrator`: Four-service federated MCP pattern (orchestrator + browser + filesystem + github) coordinated from one prompt.

## Build

Run all tests from the repository root:

```bash
mvn test
```

## Patterns

See the module documentation:

- [a2a-protocol/README.md](a2a-protocol/README.md)
- [agentic-rag-workflow/README.md](agentic-rag-workflow/README.md)
- [kafka-llm-agent/README.md](kafka-llm-agent/README.md)
- [spring-github-mcp-agent/README.md](spring-github-mcp-agent/README.md)
- [spring-cloudflare-mcp-agent/README.md](spring-cloudflare-mcp-agent/README.md)
- [federation-mcp-orchestrator/README.md](federation-mcp-orchestrator/README.md)
