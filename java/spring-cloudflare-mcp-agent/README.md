# spring-cloudflare-mcp-agent

Spring Boot module that uses:

- `Spring AI`
- `Spring AI MCP Client`
- `Cloudflare MCP servers`
- `Ollama`

The module exposes a small HTTP API that lets an LLM answer questions about a Cloudflare site, zone, Pages project, Worker, or account scope by calling Cloudflare MCP tools under the hood.

## Architecture flow

![Architecture flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## Pattern

This module demonstrates a practical AI-native Java pattern:

1. A Spring Boot application receives an operations question about Cloudflare.
2. Spring AI sends the prompt to an Ollama model.
3. The model can call Cloudflare MCP tools over remote `streamable-http`.
4. Live Cloudflare account data and product documentation are fetched through MCP instead of being hardcoded in the application.
5. The final answer is returned with Cloudflare-aware reasoning.

This is a good fit for:

- Workers and Pages troubleshooting
- DNS and zone inspection
- deployment diagnostics
- Cloudflare configuration reviews
- account-level operational assistants

## Architecture

- `config`: Spring configuration for `ChatClient`, Cloudflare token binding, and HTTP auth customization
- `business`: prompt construction and Cloudflare-question workflow
- `model`: request/response records
- `web`: HTTP controller and API error handling

## Cloudflare MCP Connections

This module configures two remote MCP connections:

- `https://mcp.cloudflare.com/mcp`
- `https://docs.mcp.cloudflare.com/mcp`

The first provides live Cloudflare API access. The second provides up-to-date Cloudflare documentation context.

## Prerequisites

You need:

1. Java 17
2. Maven
3. Ollama running locally
4. A Cloudflare API token exported as `CLOUDFLARE_API_TOKEN`

## Cloudflare Token

For automation, Cloudflare documents bearer-token authentication for its MCP servers.  
If you use an account token, Cloudflare recommends including `Account Resources: Read` so the server can auto-detect the account id.

Your exact permissions depend on what you want the agent to do. For read-only site diagnostics, start with the minimum read permissions for the Cloudflare products you use.

## Configuration

Main configuration lives in [application.yml](/Users/politrons/development/ai-architecture-patterns/java/spring-cloudflare-mcp-agent/src/main/resources/application.yml).

Important environment variables:

```bash
export CLOUDFLARE_API_TOKEN=your-token
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_CHAT_MODEL=gpt-oss:20b
```

## Run

Run the application from the module directory:

```bash
cd /Users/politrons/development/ai-architecture-patterns/java/spring-cloudflare-mcp-agent
mvn spring-boot:run
```

The API starts on `http://localhost:8080`.

## Example Request

If you want the full JSON response:

```bash
curl -X POST http://localhost:8080/api/cloudflare/ask \
  -H "Content-Type: application/json" \
  -d '{
    "scope": "broad-fire-52f6.politrons.workers.dev",
    "question": "Identify which Cloudflare resource backs this workers.dev URL. Tell me whether it is a Worker or a Pages deployment, using MCP evidence only."
  }'
```

If you want terminal-friendly output with real line breaks, use the plain-text endpoint:

```bash
curl -X POST http://localhost:8080/api/cloudflare/ask-text \
  -H "Content-Type: application/json" \
  -d '{
    "scope": "broad-fire-52f6.politrons.workers.dev",
    "question": "Inspect the endpoint https://broad-fire-52f6.politrons.workers.dev and tell me what return."
  }'
```

If you prefer to keep the JSON endpoint but render only the `answer` field cleanly in terminal:

```bash
curl -s -X POST http://localhost:8080/api/cloudflare/ask \
  -H "Content-Type: application/json" \
  -d '{
    "scope": "broad-fire-52f6.politrons.workers.dev",
    "question": "Inspect the configuration around this site and tell me if anything looks risky or misconfigured."
  }' | jq -r '.answer'
```

The `scope` field is a user hint for the model. It can be:

- a domain
- a zone name
- a Pages project name
- a Worker name
- an account-level hint such as `account overview`

## Example Response

```json
{
  "scope": "my-workers-and-pages-site.example.com",
  "question": "Inspect the configuration around this site and tell me if anything looks risky or misconfigured.",
  "answer": "Summary ...",
  "generatedAt": "2026-05-20T09:15:30.221Z"
}
```

## How It Works

The prompt instructs the model to:

- use Cloudflare API MCP tools for live account state
- use Cloudflare Docs MCP tools for current product reference
- stay read-only unless the user explicitly asks for a change
- avoid inventing zones, DNS records, deployments, routes, Workers, or bindings

For the Cloudflare API MCP server, the prompt explicitly tells the model to use the `search` tool first and then `execute`, because that server uses Cloudflare's code-mode pattern.

## Tests

From the repository root:

```bash
mvn -pl spring-cloudflare-mcp-agent test
```

From the module directory:

```bash
mvn test
```

## Debugging Tool Calling

This module now logs MCP tool exposure and tool execution flow so you can verify if the model is really invoking tools.

Key startup logs:

- `MCP tool discovered: name='...'`
- `MCP tool '...' inputSchema: ...`

Per-request logs:

- `ChatClient request ...` (from `SimpleLoggerAdvisor`)
- `ChatClient response hasToolCalls=...` (from `SimpleLoggerAdvisor`)
- `Tool call START ...` and `Tool call END ...` (from `mcp.tool.execution`)
- `LLM final message: hasToolCalls=..., toolCallCount=...`

If you see no `Tool call START` entries, the model did not invoke MCP tools and only returned plain text.
