# Multi-agent orchestrator: FAQ

## What happens if a worker does not answer or gets stuck in a loop?

Every level has a limit, and reaching it fails the turn with a clear error instead of hanging. In `fast-agent.yaml`, `timeout: 900` limits a whole turn and each worker to 900 / 60 = 15 minutes, after which the API answers 504. `max_iterations: 20` stops an agent at its 20th model call in one turn, which ends tool loops. `read_timeout_seconds: 180` limits each MCP call to 180 / 60 = 3 minutes, and `startup_timeout: 180` gives the MCP servers 3 minutes to start. In production, give workers shorter limits than the turn so the orchestrator can still report which one failed, retry only operations that are safe to repeat, and alert on frequent timeouts.

## How much does each request cost?

Every delegation adds at least one model call, and each call resends the conversation history, so cost grows with steps and history. "Save my last email about the invoice into a file" takes 7 calls: orchestrator decides (1), Gmail lists (1), orchestrator decides (1), Gmail reads (1), orchestrator delegates (1), Filesystem writes (1), orchestrator replies (1), so 1 + 1 + 1 + 1 + 1 + 1 + 1 = 7. A single agent with both tools needs about 4: list, read, write and reply. With Ollama the cost is local compute time; with the Codex option (`codexresponses.*`), the calls draw on the Codex allowance of the signed-in ChatGPT plan. In production, record tokens per call and per turn, set a token budget per turn and use smaller models for simple workers.

## How do you follow what each agent did?

With tracing: each turn gets an ID, and every model call and tool call is recorded under it with its timing, so "why did this turn take 4 minutes?" becomes a look at the slowest step. This module only writes FastAgent's local log (`fast-agent-log.jsonl`); `history_source="orchestrator"` shares the orchestrator's history with the workers, but nothing joins one turn across agents yet.

## When do you use an orchestrator, handoffs or A2A?

| | Orchestrator (this module) | Handoff | A2A |
| --- | --- | --- | --- |
| Who decides the next step | One central agent | The current agent passes the conversation to another, which takes over | Each agent is an independent service that discovers and calls others |
| Where the agents run | One process | Usually one process | Separate services, possibly from other teams or companies |
| Good for | A task split into steps with one place that knows the plan | Conversations that change topic, such as support passing to billing | Agents owned by different teams, discovered through their Agent Card |
| In this repository | `multi-agent-orchestrator` | Not shown | `a2a-agents` |

## Why not one agent with all the tools?

One agent is cheaper and simpler while the tools are few. Split into workers when tools are many or need different permissions or instructions. Here Gmail is read-only and its `check_mailbox` hook only allows the configured account, while Filesystem can only write inside its sandbox folder. Each worker sees only its own tools, so a mistake in one cannot use the other's.

## Can several users chat at the same time?

Not safely in this module. `chat_lock` runs one turn at a time and all users share the same agents and history, so a second user waits and would see the first user's context. In production, keep one conversation per user, store its history by conversation ID, and keep no user data in the agents between requests.

## How do you stop the orchestrator from inventing results?

It may only report what a worker actually returned, and code checks the important outcomes. The instruction says "Never claim tool actions succeeded without a successful worker result" and asks for the raw Gmail result to be passed on, and the `check_mailbox` hook enforces the mailbox in code. Where it matters, verify the effect itself: read the file back and compare it with the email body before replying "saved".
