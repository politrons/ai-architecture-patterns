# A2A + Ollama PoC (2 Python Agents)

This repository contains a proof of concept with two open source LLM agents running on Ollama and communicating through the A2A protocol.

The PoC demonstrates:

- Agent discovery through `/.well-known/agent-card.json`
- Message exchange through the official A2A SDK HTTP+JSON/REST routes
- Skill-based routing using the `skills` declared in each Agent Card
- Agent-to-agent delegation when another peer is a better match for the request

## Architecture flow

![Architecture flow](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## Proposed Specialization

- **FinOps Agent** (`llama3.2:3b`)
  Focused on financial KPIs, margin analysis, ROI, budgeting, and forecasting.
- **Comms Agent** (`llama3.1:8b`)
  Focused on executive writing, summarization, stakeholder communication, and customer-facing responses.

This setup allows two usage patterns:

- A client can send the request to one entry agent and let that agent evaluate whether it should answer or delegate.
- Agents can inspect peer Agent Cards and delegate to a better peer when the peer's skills are a better match.

## Architecture

```text
User/Client
   |
   | (A2A message:send)
   v
Agent A (FinOps) ----(A2A message:send + Agent Card lookup)----> Agent B (Comms)
   ^                                                            |
   |------------------- aggregated response --------------------|
```

## Project Structure

- `run_agent.py`: starts one agent from a JSON configuration file
- `run_demo.py`: SDK-based demo client for discovery and entry-agent message sending
- `a2a_poc/agent_runtime.py`: A2A SDK `AgentExecutor` implementation with delegation support
- `a2a_poc/ollama.py`: Ollama client wrapper
- `a2a_poc/scoring.py`: skill scoring and routing helpers
- `configs/finops_agent.json`: FinOps agent card and runtime configuration
- `configs/comms_agent.json`: Comms agent card and runtime configuration

## Requirements

1. Python 3.10 or newer
2. Ollama running at `http://localhost:11434`
3. The official `a2a-sdk[http-server]` package
4. The required models pulled locally

```bash
ollama pull llama3.2:3b
ollama pull llama3.1:8b
```

## Install

For local development, complete the [shared setup](../../README.md#running-a-module), then run from this module's directory.

```bash
source ../../.venv/bin/activate
```

## Run The Agents

Terminal 1:

```bash
python run_agent.py --config configs/finops_agent.json
```

Terminal 2:

```bash
python run_agent.py --config configs/comms_agent.json
```

## Test Agent-Owned Routing

In this mode the demo client sends the request to the first available entry agent. The receiving agent evaluates the request and delegates to a peer if the peer has a better matching skill.

```bash
python run_demo.py --prompt "I need a quarterly forecast with margin and ROI"
```

```bash
python run_demo.py --prompt "Write an executive email with these results"
```

## Test Agent-To-Agent Delegation

In this mode you explicitly force the request into the FinOps agent first.  
If the Comms agent is a better match, FinOps will delegate through A2A.

```bash
python run_demo.py \
  --entry-agent http://127.0.0.1:8001 \
  --prompt "Write an email to leadership explaining the sales decline"
```

The response metadata includes:

- `servedBy`
- `servedBySkill`
- `delegatedBy`
- routing scores

## Run The Evaluation Harness

The evaluation harness validates delegation behavior without calling Ollama or starting HTTP servers.

```bash
python -m pytest tests/evaluation -q
```

Current evaluation cases:

- FinOps delegates writing requests to Comms.
- Comms delegates finance requests to FinOps.
- FinOps answers locally when its own skill is the best match.

## Raw `message:send` Example

```bash
curl -s http://127.0.0.1:8001/message:send \
  -H "Content-Type: application/json" \
  -H "A2A-Version: 1.0" \
  -d '{
    "message": {
      "messageId": "msg-1",
      "role": "ROLE_USER",
      "parts": [{"text": "Calculate ROI for a 20000 EUR investment with a 26000 EUR return"}]
    }
  }' | jq
```

## A2A Compatibility Notes

This PoC uses the official Python SDK for the A2A server and client path:

- SDK `AgentCard`, `Message`, `Part`, `SendMessageRequest`, `Task`, and `TaskStatus` models
- SDK `AgentExecutor`
- SDK `DefaultRequestHandler`
- SDK HTTP+JSON/REST routes, including `/.well-known/agent-card.json` and `/message:send`
- SDK client discovery and message sending in `run_demo.py`

This PoC does not currently implement production-grade behavior for:

- streaming responses
- persistent task storage
- authentication and authorization
- semantic routing
- push notifications

The project pins `protobuf<7` because `a2a-sdk==1.0.2` currently expects descriptor APIs that are not available in protobuf 7.x.

## References

- A2A specification: <https://a2a-protocol.org/dev/specification/>
- Official A2A repository: <https://github.com/a2aproject/A2A>
