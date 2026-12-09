# Service Workflow

This document explains how the A2A + Ollama proof of concept works using the current two-agent use case.

## Use Case

The user wants help with two related business tasks:

- Analyze financial information, such as margin, ROI, costs, budget, and forecast.
- Turn that analysis into clear executive communication, such as an email or stakeholder update.

The PoC models this with two specialized agents:

- `FinOps Agent`
  Handles finance, KPI, ROI, margin, budget, and forecast requests.
- `Comms Agent`
  Handles writing, summarization, stakeholder communication, and customer-facing responses.

Each agent runs as an independent FastAPI service. A2A protocol handling is provided by the official `a2a-sdk`; the project code owns the agent execution logic, Ollama calls, skill scoring, and delegation policy.

## Main Runtime Flow

```text
Client
  |
  | GET /.well-known/agent-card.json
  v
FinOps Agent

Client
  |
  | GET /.well-known/agent-card.json
  v
Comms Agent

Client
  |
  | POST /message:send
  v
Selected Agent
  |
  | optional peer lookup + delegation
  v
Peer Agent
  |
  | task response
  v
Selected Agent
  |
  | task response
  v
Client
```

## Step 1: Start The Agents

Each agent is started from a JSON config file.

```bash
python run_agent.py --config configs/finops_agent.json
python run_agent.py --config configs/comms_agent.json
```

The config defines:

- host and port
- Ollama model
- peer agents
- system prompt
- Agent Card metadata
- skills exposed by the agent
- delegation settings

At startup, `run_agent.py` loads this config and creates an SDK-backed runtime:

- `AgentRuntime` implements the SDK `AgentExecutor` interface.
- `DefaultRequestHandler` handles A2A request semantics.
- `InMemoryTaskStore` stores task state for the running process.
- SDK REST routes expose `/.well-known/agent-card.json`, `/message:send`, `/tasks/{id}`, `/tasks`, and related endpoints.

## Step 2: Agent Card Discovery

Every agent exposes its Agent Card at:

```text
GET /.well-known/agent-card.json
```

For this PoC:

- FinOps runs at `http://127.0.0.1:8001`
- Comms runs at `http://127.0.0.1:8002`

The demo client reads both cards before routing:

```bash
python run_demo.py --show-cards --prompt "I need a quarterly forecast with margin and ROI"
```

The Agent Card tells the client or another agent:

- the agent name
- the protocol endpoint
- the supported interface
- input and output modes
- skills
- skill tags and examples

## Step 3: Skill-Based Routing

Routing is owned by the receiving agent. The demo client does not score skills.

The agent checks the user prompt against its own card and peer cards using:

- `skills.tags`
- `skills.examples`
- skill names

Example prompt:

```text
I need a quarterly forecast with margin and ROI
```

This prompt matches the FinOps card because it contains finance-oriented terms such as:

- `forecast`
- `margin`
- `ROI`

If the current entry agent is FinOps, it answers locally. If the current entry agent is Comms, Comms can delegate to FinOps because FinOps has the stronger skill match.

## Step 4: A2A `message:send`

The client sends a message payload to the entry agent:

```text
POST /message:send
```

Example payload:

```json
{
  "message": {
    "messageId": "generated-message-id",
    "role": "ROLE_USER",
    "parts": [
      {
        "text": "I need a quarterly forecast with margin and ROI",
        "mediaType": "text/plain"
      }
    ],
    "metadata": {
      "source": "run_demo.py",
      "delegation": {
        "hopCount": 0,
        "visitedAgents": []
      }
    }
  }
}
```

The SDK parses the request into `SendMessageRequest`, `Message`, and `Part` protobuf objects. The project executor extracts text from the SDK `RequestContext`, evaluates local and peer skills, and decides whether to answer locally or delegate.

## Step 5: Local Answer Path

If the receiving agent is the best match, it answers locally.

For the financial prompt, FinOps:

1. Builds a system prompt from its configured role and Agent Card skills.
2. Sends the user request to Ollama through `/api/chat`.
3. Wraps the response in an SDK `Task` object.
4. Returns the task to the client.

The response includes metadata like:

```json
{
  "servedBy": "FinOps Agent",
  "servedByModel": "llama3.2:3b",
  "servedBySkill": "Financial KPI analysis",
  "localScore": 4.0
}
```

## Step 6: Delegation Path

Delegation happens when a peer agent scores higher than the current agent.

Example:

```bash
python run_demo.py \
  --entry-agent http://127.0.0.1:8001 \
  --prompt "Write an email to leadership explaining the sales decline"
```

In this command, the client sends the request to FinOps first.  
The text is a writing task, so Comms scores higher.

The FinOps agent then:

1. Fetches the Comms Agent Card if it is not cached.
2. Compares local and peer skill scores.
3. Adds delegation metadata:
   - `hopCount`
   - `visitedAgents`
4. Sends the same SDK `SendMessageRequest` to Comms through the SDK HTTP+JSON client.
5. Receives the Comms task response.
6. Returns the delegated answer to the original client with routing metadata.

The agent console also logs the routing decision. A delegation case produces messages like:

```text
FinOps Agent evaluated request routing: localSkill=None localScore=0.00 hop=0 prompt='Write an email to leadership explaining the sales decline'
Routing decision: FinOps Agent will delegate to Comms Agent because peerSkill='Writing and communication' peerScore=4.40 is higher than localSkill=None localScore=0.00.
Delegation completed: FinOps Agent received a task response from Comms Agent.
```

Example metadata:

```json
{
  "servedBy": "Comms Agent",
  "servedBySkill": "Writing and communication",
  "delegatedBy": "FinOps Agent",
  "routing": {
    "localScore": 0.0,
    "peerScore": 4.4
  }
}
```

## Loop Protection

Delegation uses two controls:

- `max_hops`
  Limits how many times a request can be delegated.
- `visitedAgents`
  Tracks agents that already handled the request.

These fields prevent simple routing loops between peers.

## Failure Behavior

If peer discovery or delegation fails, the receiving agent falls back to a local answer.

If Ollama fails or returns an empty response, the agent returns a failed task with a clear error message in `status.message.parts`.

## Evaluation Harness

The project includes a pytest-based evaluation harness in `tests/evaluation/test_delegation.py`.

It validates routing and delegation without starting HTTP servers or calling Ollama:

- FinOps delegates writing prompts to Comms.
- Comms delegates finance prompts to FinOps.
- FinOps answers locally when the financial skill score is already the best match.

Run it with:

```bash
python -m pytest tests/evaluation -q
```

## What This PoC Proves

The current service demonstrates that:

- Agents can advertise their capabilities through Agent Cards.
- A client can use any available agent as an entry point.
- An agent can act as a router and delegate to a better peer by inspecting Agent Cards.
- SDK task responses can carry both the answer and routing trace metadata.

## Current Limits

This is intentionally a minimal workflow.

It does not yet include:

- streaming responses
- persistent tasks
- authentication
- semantic routing
- tests
- containerized startup
