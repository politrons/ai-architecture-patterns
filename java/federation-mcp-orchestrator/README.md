# Federation Agent Orchestrator

Federated agent orchestration pattern implemented with 4 independent Spring Boot services and local LLMs.

## Architecture flow

![Architecture flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## Services

- `federation-orchestrator-agent`: receives one business prompt, creates an execution plan, and coordinates the workflow.
- `federation-browser-agent`: uses Browser MCP (Playwright MCP) to research the requested algorithm.
- `federation-filesystem-agent`: uses Filesystem MCP to create and write local files.
- `federation-github-agent`: uses GitHub MCP to publish the final file into a target repository.

## Pattern

1. User sends one prompt to the orchestrator.
2. Orchestrator LLM decomposes the prompt into browser/filesystem/github tasks.
3. Browser + filesystem(create) run in parallel.
4. Filesystem(write) persists the Java source code generated from browser research.
5. GitHub agent publishes the same file content to the configured repository/branch.

## Federated Flow Diagram

Pattern mapping (original design of this project):

- `Direct Prompting`: user prompt enters the orchestrator and worker agents.
- `Query Rewriting` (adapted here as query decomposition): one prompt is transformed into specialized prompts per agent.
- `Guardrails`: policy/runtime/output checks at orchestrator and workers.

```text
+-------------+      +--------------------------+      +----------------------+
| User Prompt | ---> | Federation Orchestrator  | ---> | Query decomposition  |
+-------------+      +--------------------------+      +----------------------+
                                                           |
                                                           v
                                          +--------------------------------------+
                                          | Guardrail: no implementation in plan |
                                          +--------------------------------------+
                                               |                         |
                                               v                         v
                                   +------------------+      +--------------------------+
                                   | Browser Agent    |      | Filesystem Create Agent  |
                                   +------------------+      +--------------------------+
                                           |                           |
                                           v                           v
                     +---------------------------------------+   +-------------------------------+
                     | Guardrail: browser MCP + non-empty   |   | Guardrail: create success    |
                     +---------------------------------------+   +-------------------------------+
                                           |
                                           v
                                  +-----------------------+
                                  | Extract Java Source   |
                                  +-----------------------+
                                           |
                                           v
                                +-------------------------+
                                | Filesystem Write Agent  |
                                +-------------------------+
                                           |
                                           v
                           +--------------------------------------+
                           | Guardrail: filesystem write success  |
                           +--------------------------------------+
                                           |
                                           v
                               +-------------------------+
                               | GitHub Publish Agent    |
                               +-------------------------+
                                           |
                                           v
                           +----------------------------------+
                           | Guardrail: github publish success|
                           +----------------------------------+
                                           |
                                           v
                              +-------------------------------+
                              | Final Orchestrator Response   |
                              +-------------------------------+
```

## Safety Guarantees

- Worker agents (`browser`, `filesystem`, `github`) enforce MCP execution at runtime.
- If a worker answers without executing at least one MCP tool call, the request fails.
- The orchestrator is restricted to planning/delegation only:
  - it rejects plans that contain implementation code,
  - it refuses to synthesize Java code itself,
  - it only forwards Java source returned by the browser worker to filesystem/github workers.

## Prerequisites

1. Java 17+
2. Maven
3. Ollama running locally
4. Node.js 20+ (for Playwright MCP + Filesystem MCP via `npx`)
5. Docker (for GitHub MCP default launch command)
6. `GITHUB_PERSONAL_ACCESS_TOKEN` exported

## Environment Variables

Shared:

```bash
export OLLAMA_BASE_URL=http://localhost:11434
```

Agent models (can be different):

```bash
export BROWSER_OLLAMA_CHAT_MODEL=qwen3.5:latest
export FILESYSTEM_OLLAMA_CHAT_MODEL=qwen3.5:latest
export GITHUB_OLLAMA_CHAT_MODEL=qwen3.5:latest
export ORCHESTRATOR_OLLAMA_CHAT_MODEL=qwen3.5:latest
```

MCP launch commands:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN=your_token_here
export BROWSER_MCP_LAUNCH_COMMAND="npx -y @playwright/mcp@latest --headless --browser firefox"
export BROWSER_PREINSTALL_ENABLED=true
export BROWSER_PREINSTALL_COMMAND="npx -y playwright install firefox"
export BROWSER_PREINSTALL_TIMEOUT=15m
export FILESYSTEM_MCP_ALLOWED_DIRECTORY="/Users/your-user/development"
export FILESYSTEM_MCP_LAUNCH_COMMAND="npx -y @modelcontextprotocol/server-filesystem ${FILESYSTEM_MCP_ALLOWED_DIRECTORY}"
export GITHUB_MCP_LAUNCH_COMMAND="docker run -i --rm -e GITHUB_PERSONAL_ACCESS_TOKEN -e GITHUB_TOOLSETS ghcr.io/github/github-mcp-server stdio"
export GITHUB_TOOLSETS=default,repos,pull_requests
export FEDERATION_LOCAL_REPOSITORIES_BASE_DIR="/Users/your-user/development"
```

GitHub PAT permissions required for publish:

- Classic token: `repo`
- Fine-grained token: repository `Contents` with `Read and write` on target repository

Note: first Browser agent execution may take longer because preinstall downloads Firefox binaries.

## Run

From repository root, run each service in a dedicated terminal:

```bash
mvn -pl federation-mcp-orchestrator/federation-browser-agent spring-boot:run
mvn -pl federation-mcp-orchestrator/federation-filesystem-agent spring-boot:run
mvn -pl federation-mcp-orchestrator/federation-github-agent spring-boot:run
mvn -pl federation-mcp-orchestrator/federation-orchestrator-agent spring-boot:run
```

Default ports:

- orchestrator: `8090`
- browser: `8091`
- filesystem: `8092`
- github: `8093`

## End-to-end example

```bash
curl -X POST http://localhost:8090/api/federation/execute \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create a new Java class that implements Bubble Sort using a modern, readable approach.",
    "repository": "https://github.com/politrons/AgentCode",
    "branch": "main",
    "outputPath": "src/main/java/com/example/Bubble.java"
  }'
```

The orchestrator response includes the generated plan, browser answer, filesystem operations result, and GitHub publish result.

## Local File Location

The filesystem worker writes to:

`<FEDERATION_LOCAL_REPOSITORIES_BASE_DIR>/<repository-name>/<outputPath>`

Example:

- `FEDERATION_LOCAL_REPOSITORIES_BASE_DIR=/Users/politrons/development`
- `repository=https://github.com/politrons/AgentCode`
- `outputPath=src/main/java/com/example/Bubble.java`

Final local file path:

`/Users/politrons/development/AgentCode/src/main/java/com/example/Bubble.java`

## Orchestrator Logs Example

```text
+==============================================================================+
| [FEDERATION][AGENT:BROWSER][INVOKE:TASK]
+------------------------------------------------------------------------------+
| task:
| Search for modern bubble sort implementation patterns and best practices for Java
| 
+==============================================================================+

2026-05-25T15:41:05.855+02:00  INFO 65711 --- [pool-2-thread-2] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:FILESYSTEM][INVOKE:CREATE]
+------------------------------------------------------------------------------+
| operation: create
| path: /Users/politrons/development/AgentCode/src/main/java/com/example/Bubble.java
| task:
| Create Bubble.java file with bubble sort implementation in src/main/java/com/example/ directory
| 
+==============================================================================+

2026-05-25T15:42:30.076+02:00  INFO 65711 --- [pool-2-thread-2] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:FILESYSTEM][COMPLETED:CREATE]
+------------------------------------------------------------------------------+
| status: OK
| durationMs: 84220
| answerChars: 616
| message: Agent FILESYSTEM finished successfully.
| path: /Users/politrons/development/AgentCode/src/main/java/com/example/Bubble.java
| 
+==============================================================================+

2026-05-25T15:47:30.181+02:00  INFO 65711 --- [pool-2-thread-1] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:BROWSER][COMPLETED:TASK]
+------------------------------------------------------------------------------+
| status: OK
| durationMs: 384326
| answerChars: 1965
| message: Agent BROWSER finished successfully.
| 
+==============================================================================+

2026-05-25T15:47:30.182+02:00  INFO 65711 --- [nio-8090-exec-1] c.e.f.b.FederationOrchestratorService    : Java source extracted from Browser response: sourceChars=919.
2026-05-25T15:47:30.182+02:00  INFO 65711 --- [nio-8090-exec-1] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:FILESYSTEM][INVOKE:WRITE]
+------------------------------------------------------------------------------+
| operation: write
| path: /Users/politrons/development/AgentCode/src/main/java/com/example/Bubble.java
| task:
| Create Bubble.java file with bubble sort implementation in src/main/java/com/example/ directory
| content:
| public class BubbleSortExample { 
|     static void bubbleSort(int[] arr) { 
|         int n = arr.length; 
|         int temp = 0; 
|         for(int i=0; i < n; i++){ 
|             for(int j=1; j < (n-i); j++){ 
|                 if(arr[j-1] > arr[j]){ 
|                     //swap elements 
|                     temp = arr[j-1]; 
|                     arr[j-1] = arr[j]; 
|                     arr[j] = temp; 
|                 } 
|             } 
|         } 
|     } 
|     
|     public static void main(String[] args) { 
|         int arr[] ={3,60,35,2,45,320,5}; 
|         System.out.println("Array Before Bubble Sort"); 
|         for(int i=0; i < arr.length; i++){ 
|             System.out.print(arr[i] + " "); 
|         } 
|         System.out.println(); 
|         bubbleSort(arr); 
|         System.out.println("Array After Bubble Sort"); 
|         for(int i=0; i < arr.length; i++){ 
|             System.out.print(arr[i] + " "); 
|         } 
|     } 
| }
| 
+==============================================================================+

2026-05-25T15:48:13.530+02:00  INFO 65711 --- [nio-8090-exec-1] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:FILESYSTEM][COMPLETED:WRITE]
+------------------------------------------------------------------------------+
| status: OK
| durationMs: 43348
| answerChars: 318
| message: Agent FILESYSTEM finished successfully.
| path: /Users/politrons/development/AgentCode/src/main/java/com/example/Bubble.java
| 
+==============================================================================+

2026-05-25T15:48:13.530+02:00  INFO 65711 --- [nio-8090-exec-1] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:GITHUB][INVOKE:PUBLISH]
+------------------------------------------------------------------------------+
| repository: https://github.com/politrons/AgentCode
| branch: main
| path: src/main/java/com/example/Bubble.java
| task:
| Commit and push the new Bubble.java file to the main branch of the politrons/AgentCode repository
| content:
| public class BubbleSortExample { 
|     static void bubbleSort(int[] arr) { 
|         int n = arr.length; 
|         int temp = 0; 
|         for(int i=0; i < n; i++){ 
|             for(int j=1; j < (n-i); j++){ 
|                 if(arr[j-1] > arr[j]){ 
|                     //swap elements 
|                     temp = arr[j-1]; 
|                     arr[j-1] = arr[j]; 
|                     arr[j] = temp; 
|                 } 
|             } 
|         } 
|     } 
|     
|     public static void main(String[] args) { 
|         int arr[] ={3,60,35,2,45,320,5}; 
|         System.out.println("Array Before Bubble Sort"); 
|         for(int i=0; i < arr.length; i++){ 
|             System.out.print(arr[i] + " "); 
|         } 
|         System.out.println(); 
|         bubbleSort(arr); 
|         System.out.println("Array After Bubble Sort"); 
|         for(int i=0; i < arr.length; i++){ 
|             System.out.print(arr[i] + " "); 
|         } 
|     } 
| }
| 
+==============================================================================+

2026-05-25T15:49:14.559+02:00  INFO 65711 --- [nio-8090-exec-1] c.e.f.b.FederationOrchestratorService    : 
+==============================================================================+
| [FEDERATION][AGENT:GITHUB][COMPLETED:PUBLISH]
+------------------------------------------------------------------------------+
| status: OK
| durationMs: 61029
| answerChars: 155
| message: Agent GITHUB finished successfully.
| repository: https://github.com/politrons/AgentCode
| path: src/main/java/com/example/Bubble.java
| 
+==============================================================================+

```
