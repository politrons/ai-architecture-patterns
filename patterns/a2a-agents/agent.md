# Agent Memory

This file captures the project context that should survive across future sessions.

## Goal

Build and evolve a Python proof of concept where two local Ollama-based agents communicate through the A2A protocol using Agent Cards for discovery and skill-based routing.

## Current Scope

- Two agents are implemented:
  - `FinOps Agent`
  - `Comms Agent`
- Each agent exposes:
  - `GET /.well-known/agent-card.json`
  - `POST /message:send`
- Each agent can:
  - answer locally with its configured Ollama model
  - inspect peer Agent Cards
  - delegate to a peer when that peer scores higher for the request

## Runtime Components

- `run_agent.py`
  Starts one FastAPI-based agent runtime from a JSON config file.
- `run_demo.py`
  SDK-based demo client that discovers Agent Cards, sends to an entry agent, and prints execution metadata.
- `a2a_poc/config.py`
  Loads agent configuration from JSON into dataclasses.
- `a2a_poc/agent_runtime.py`
  Core A2A runtime implemented as an SDK `AgentExecutor`:
  - builds an SDK `AgentCard`
  - mounts SDK HTTP+JSON/REST routes
  - handles SDK `RequestContext` execution
  - looks up peer cards
  - applies delegation with hop tracking
  - returns SDK `Task` objects compatible with A2A responses
- `a2a_poc/scoring.py`
  Simple keyword-based routing over `skills.tags`, `skills.examples`, and skill names.
- `a2a_poc/ollama.py`
  Sends non-streaming chat requests to Ollama `/api/chat`.
- `tests/evaluation/test_delegation.py`
  Pytest-based evaluation harness for agent routing and delegation behavior.

## Current Agent Roles

- `FinOps Agent`
  Intended for ROI, budget, cost analysis, forecasting, and KPI discussions.
- `Comms Agent`
  Intended for executive summaries, stakeholder messaging, customer replies, and structured writing.

## Assumptions

- Ollama is reachable at `http://localhost:11434`.
- A2A protocol handling uses `a2a-sdk[http-server]`.
- `protobuf` is pinned below 7 because `a2a-sdk==1.0.2` expects descriptor APIs removed in protobuf 7.x.
- The default local models are:
  - `llama3.2:3b` for FinOps
  - `llama3.1:8b` for Comms
- The PoC favors clarity over full protocol coverage.
- Routing is heuristic, not semantic. It is based on text matching, not embeddings or a classifier.

## Coding Conventions

- All code comments and docstrings must be written in English.
- Runtime logs, CLI output, exception messages, and operational status text must be written in English.
- Keep user-facing documentation in English unless a future requirement explicitly says otherwise.
- Keep Agent Card metadata and default prompts in English unless multilingual behavior is intentionally added.
- Prefer concise comments that explain intent or non-obvious behavior, not trivial line-by-line narration.

## Known Gaps

- No `message:stream`
- No persistent task store
- No authentication, authorization, or signed agent identity
- No retry strategy or circuit breaker for peer delegation
- No tests yet
- No containerization yet

## Important Behavior

- Delegation is bounded by `max_hops` from the agent config.
- A `visitedAgents` list is carried in request metadata to avoid simple routing loops.
- Skill scoring must stay in the agent runtime; the demo client should not duplicate routing decisions.
- If delegation fails, the current agent falls back to answering locally.
- Responses include execution metadata such as `servedBy`, `servedByModel`, `servedBySkill`, and optionally `delegatedBy`.
- The runtime logs routing decisions, including when one agent delegates to a peer because the peer skill score is higher.
- The evaluation harness must avoid real Ollama calls and external HTTP servers; use monkeypatching and cached peer Agent Cards for deterministic routing checks.

## How To Run

Install dependencies:

```bash
pip install -r requirements.txt
```

Start both agents:

```bash
python run_agent.py --config configs/finops_agent.json
python run_agent.py --config configs/comms_agent.json
```

Run the demo client:

```bash
python run_demo.py --prompt "I need a quarterly forecast with ROI and margin"
python run_demo.py --entry-agent http://127.0.0.1:8001 --prompt "Write a customer-facing update about delays"
```

Run the evaluation harness:

```bash
python -m pytest tests/evaluation -q
```

## Recommended Next Steps

If the project continues in later sessions, the highest-value improvements are:

1. Add tests for routing and delegation behavior.
2. Add protocol coverage for streaming and task retrieval.
3. Replace keyword routing with an embedding-based or classifier-based selector.
4. Add structured schemas for agent inputs and outputs.
5. Add Docker or Compose support for reproducible local startup.

## Source References

- A2A specification: <https://a2a-protocol.org/dev/specification/>
- Official A2A repository: <https://github.com/a2aproject/A2A>
