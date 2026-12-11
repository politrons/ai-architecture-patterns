# spring-github-mcp-agent

Spring Boot module that uses:

- `Spring AI`
- `Spring AI MCP Client`
- `GitHub's official MCP Server`
- `Ollama`

The module exposes a small HTTP API that lets an LLM answer repository questions by calling GitHub MCP tools under the hood.

## Architecture flow

![Architecture flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## Pattern

This module demonstrates a practical AI-native Java pattern:

1. A Spring Boot application receives a repository question.
2. Spring AI sends the prompt to an Ollama model.
3. The model can call tools exposed by the GitHub MCP server.
4. GitHub data is fetched live through MCP instead of being hardcoded in the application.
5. The final answer is returned with repository-aware reasoning.

This is a good fit for:

- issue triage
- pull request summaries
- release-note drafting
- GitHub Actions failure investigation
- repository-level engineering assistants

## Architecture

- `config`: Spring configuration for `ChatClient`
- `business`: prompt construction and repository-question workflow
- `model`: request/response records
- `util`: small repository parsing helpers
- `web`: HTTP controller

## Prerequisites

You need:

1. Java 17
2. Maven
3. Ollama running locally
4. Docker
5. A GitHub personal access token exported as `GITHUB_PERSONAL_ACCESS_TOKEN`

The default MCP launch command uses Docker and starts GitHub's official MCP server over STDIO.

## Configuration

Important environment variables:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN=your-token
export GITHUB_TOOLSETS=default,actions
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_CHAT_MODEL=llama3.2:3b
```

Optional override if you want to run a local GitHub MCP binary instead of Docker:

```bash
export GITHUB_MCP_LAUNCH_COMMAND="/absolute/path/github-mcp-server stdio"
```

## Run

Run the application from the module directory:

```bash
mvn spring-boot:run
```

The API starts on `http://localhost:8080`.

## Example Request

```bash
curl -X POST http://localhost:8080/api/github/ask \
  -H "Content-Type: application/json" \
  -d '{
    "repository": "https://github.com/politrons/FunctionalRust",
    "question": "Review the open issues and tell me which ones look highest priority and why."
  }'
```

The `repository` field accepts:

- `owner/name`
- `https://github.com/owner/name`

## Example Response

```json
{
  "repository": "https://github.com/politrons/FunctionalRust",
  "question": "Review the open issues and tell me which ones look highest priority and why.",
  "answer": "Summary ...",
  "generatedAt": "2026-05-18T10:15:30.221Z"
}
```

## How It Works

The prompt instructs the model to:

- stay inside one repository
- use GitHub MCP tools before answering
- avoid inventing repository state
- base prioritization on evidence from issue titles, bodies, labels, comments, pull requests, or workflow failures

That means the priority is not guessed from static Java code. It is inferred from live GitHub context fetched through MCP.
