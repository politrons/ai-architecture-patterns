# Human in the loop: frequently asked questions

Questions a client or an interviewer is likely to ask about this pattern. Each answer
says what the examples in this folder do today and what a production system adds.

Two words used throughout:

- **Action**: the step with an effect outside the agent, such as sending an email or
  writing a file. It is the step the human approves.
- **Pending request**: an action the agent has proposed and that is waiting for a human
  decision.

---

## Who is allowed to approve, and how do you authorize them?

**Short answer.** Approving is a permission like any other. The service must know who
is calling (authentication) and check that this person may approve this kind of action
(authorization) before it resumes the agent.

**In this folder.**

- *Normal*: whoever is sitting at the terminal approves by typing `APPROVE`. The code
  refuses to run without a real terminal (`sys.stdin.isatty()`), so a script cannot
  approve on its own.
- *Persisted*: `POST /requests/{id}/review` has no authentication. Anyone who can reach
  port 8017 can approve any request.

**In production.** Put the API behind the company login (for example, a token from the
identity provider) and keep a rule per action. Example: any employee may approve
writing a file in their own folder, but only someone in the finance group may approve
an email to an external address. Also forbid self-approval: the person who asked for
the action should not be the one who approves it.

---

## What happens to a request that waits for days? Does it expire?

**Short answer.** It should. An approval given today for a proposal made last week may
rely on facts that are no longer true.

**In this folder.**

- *Normal*: the request lives only while the terminal waits for an answer. Closing it
  loses the request.
- *Persisted*: the request stays in PostgreSQL forever. Nothing expires it.

**In production.** Store when each request was created and an expiry time. A periodic
job rejects the expired ones and tells the requester. Example: with a 48-hour limit, a
request created on Monday at 09:00 expires on Wednesday at 09:00 (Monday 09:00 plus
2 days of 24 hours each).

---

## If the service crashes right after the approval, can the action run twice?

**Short answer.** Yes, unless the action is idempotent. *Idempotent* means that doing
it twice leaves the same result as doing it once.

**In this folder.** The persisted example resumes the agent and deletes the request
inside one PostgreSQL transaction, but the file is written by the Filesystem MCP server,
outside that transaction. If the process dies after the file is written and before the
transaction commits, the request is still pending. Approving it again writes the file
again. Here that is harmless: writing the same text to the same file twice leaves the
same file. Sending an email twice is not harmless.

**In production.**

- Give each approved action an ID and record "done" next to it. Before executing, check
  whether that ID is already done.
- Prefer services that accept an *idempotency key*: the caller sends the same key on a
  retry and the service does the work only once.
- For an email, the normal example already narrows the risk: it allows exactly one
  draft and one send of that same draft ID.

---

## What is kept for the audit?

**Short answer.** Who proposed what, who approved or rejected it, when, and what was
actually executed.

**In this folder.** Nothing is kept after the decision. The persisted example deletes
the LangGraph thread (`adelete_thread`) once the request is approved or rejected, so the
proposal and the decision disappear from the database.

**In production.** Write an audit record before deleting the working state: request ID,
proposed arguments, requester, reviewer, decision, timestamps and the result of the
action. Keep it in a table nobody can update. `governed-decision-support` in this
repository shows a hash-chained audit trail: each record includes a fingerprint of the
previous one, so changing an old record breaks the chain and is detected.

---

## Does it work with several instances of the service at the same time?

**Short answer.** The persisted version can, because the state lives in PostgreSQL and
not in the process. The normal version cannot.

**In this folder.**

- *Normal*: the pending request is a Python object in one terminal session.
- *Persisted*: any instance can resume a request by its `thread_id`. But two reviewers
  who approve the same request at the same moment could both read it as pending and both
  resume it.

**In production.** Claim the request before resuming it. Example: a `status` column that
an instance changes from `pending` to `in_review` only if it is still `pending`, in one
SQL update. The first instance wins; the second sees that nothing was updated and
returns "already being reviewed".

---

## When do you choose the in-memory version and when the persisted one?

**Short answer.** It depends on how long the approval must survive.

| | Normal (in memory) | Persisted (PostgreSQL) |
| --- | --- | --- |
| The reviewer answers | Within seconds, in the same session | Minutes or days later, from anywhere |
| A restart | Loses the request | Keeps it |
| Extra infrastructure | None | A database |
| Typical use | A developer confirming a command in a CLI | A business approval: a payment, an external email, a contract |

---

## Why pause before the tool call and not after the model's answer?

**Short answer.** Because the tool call is where the effect happens. Pausing there shows
the reviewer the exact arguments that will run, not a description of them.

**In this folder.** The persisted example uses `HumanInTheLoopMiddleware` with
`interrupt_on={"write_file": ...}`. The reviewer sees the real `path` and `content`. On
approval, `Command(resume=...)` runs that saved call without asking the model again, so
the model cannot change the text between the review and the write.

---

## How do you stop the agent from doing something it was not approved for?

**Short answer.** Give the agent only the tools it needs, and check every call in code,
not only in the prompt.

**In this folder.**

- *Persisted*: of all the Filesystem MCP tools, the agent receives only `write_file`.
- *Normal*: a `before_tool_call` hook allows exactly one `createGmailDraft` followed by
  one `sendGmailDraft` with the same draft ID. Anything else raises `PermissionError`.
  It also checks that the recipient is exactly the one in the user's request.

A prompt can be ignored by the model or overridden by text inside the data. A check in
code cannot.

---

## How would you make the approval screen usable for a business user?

**Short answer.** Show the action in business terms, with the evidence behind it, and
make approve, reject and edit explicit.

**In production.** A page or a message in the team's chat with: what will happen
("Write `invoice-42.txt` with this text"), why the agent proposes it, the data it used,
and buttons to approve, reject, or edit and approve. If editing is allowed, the edited
arguments are what gets executed and what goes into the audit.
