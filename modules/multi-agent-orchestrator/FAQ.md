# Multi-agent orchestrator: frequently asked questions

Questions a client or an interviewer is likely to ask about this pattern. Each answer
says what this module does today and what a production system adds.

Words used throughout:

- **Orchestrator**: the agent that receives the user's request, splits it into steps and
  hands each step to a worker. Here, `orchestrator`.
- **Worker**: a specialist agent with its own tools. Here, `filesystem` (Filesystem MCP)
  and `gmail` (Gmail MCP, read-only).
- **Turn**: one user message and everything the agents do until the reply.

---

## What happens if a worker does not answer or gets stuck in a loop?

**Short answer.** Every level needs a limit: time per worker, time per turn and number
of model calls. When a limit is reached, the turn fails with a clear error instead of
hanging.

**In this module** (`fast-agent.yaml`, section `orchestrator`):

- `timeout: 900`: a whole turn may last 900 seconds, which is 900 / 60 = 15 minutes.
  After that the API answers 504. The same value is each worker's limit
  (`child_timeout_sec`).
- `max_iterations: 20`: an agent may call the model at most 20 times in one turn, so a
  loop of tool calls stops at the 20th.
- `read_timeout_seconds: 180`: each MCP server call may take 180 / 60 = 3 minutes.
- `startup_timeout: 180`: the MCP servers must start within 3 minutes.

**In production.** Shorter limits per worker than per turn (so the orchestrator can
still report which worker failed), retries only for operations that are safe to repeat,
and an alert when a worker times out often.

---

## How much does each request cost?

**Short answer.** Every delegation is at least one more model call, and each call sends
the conversation history. Cost grows with the number of steps and with the history.

**Example.** "Save my last email about the invoice into a file" takes, at least: the
orchestrator decides (1 call), Gmail lists the message (1), the orchestrator decides
again (1), Gmail reads it (1), the orchestrator delegates (1), Filesystem writes it (1),
the orchestrator replies (1). That is 1 + 1 + 1 + 1 + 1 + 1 + 1 = 7 model calls for one
user message. A single agent with both tools could need about 4: list (1) + read (1) +
write (1) + reply (1) = 4.

**In this module.** With Ollama the cost is local time, not money. With the Codex
option (`codexresponses.*`), every call is billed by tokens.

**In production.** Record tokens per call and per turn, set a token budget per turn,
and use a smaller model for simple workers.

---

## How do you follow what each agent did?

**Short answer.** With tracing: every turn gets an ID, and every model call and tool
call inside it is recorded under that ID, with its timing.

**In this module.** FastAgent writes a local log (`fast-agent-log.jsonl`), and
`history_source="orchestrator"` lets workers see the orchestrator's history. There is no
trace that joins one turn across agents yet.

**In production.** OpenTelemetry or Langfuse spans: one for the turn, one per
delegation, one per model call and one per MCP call. You can then answer "why did this
turn take 4 minutes?" by looking at which span was slow.

---

## When do you use an orchestrator, when handoffs, and when A2A?

| | Orchestrator (this module) | Handoff | A2A |
| --- | --- | --- | --- |
| Who decides the next step | One central agent | The current agent passes the conversation to another, which takes over | Each agent is an independent service that discovers and calls others |
| Where the agents run | One process | Usually one process | Separate services, possibly from other teams or companies |
| Good for | A task split into steps with one place that knows the plan | Conversations that change topic, such as a support bot passing to billing | Agents owned by different teams, discovered through their Agent Card |
| In this repository | `multi-agent-orchestrator` | Not shown | `a2a-agents` |

---

## Why not one agent with all the tools?

**Short answer.** One agent is cheaper and simpler while the tools are few. Split into
workers when the tools are many, need different permissions, or need different
instructions.

**In this module.** Gmail is read-only and its hook (`check_mailbox`) only allows the
configured account. Filesystem can only write inside its sandbox folder. Each worker sees
only its own tools, so a mistake in one cannot use the other's.

---

## Can several users chat at the same time?

**Short answer.** Not safely in this module, and that is intentional for a demo.

**In this module.** `chat_lock` lets one turn run at a time, and all users share the same
agents and history. A second user waits, and would see the first user's context.

**In production.** One conversation per user, with its own history stored by
conversation ID, and agents that keep no user data between requests.

---

## How do you stop the orchestrator from inventing results?

**Short answer.** It may only report what a worker actually returned, and the code
checks the important outcomes rather than trusting the model's words.

**In this module.** The instruction says "Never claim tool actions succeeded without a
successful worker result" and asks for the raw Gmail result to be passed on. The
`check_mailbox` hook enforces the mailbox in code. In production, verify the effect
itself where it matters: for example, read the file back and compare it with the email
body before replying "saved".
