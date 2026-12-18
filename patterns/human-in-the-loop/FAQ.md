# Human in the loop: FAQ

## Who is allowed to approve, and how do you authorize them?

Approving is a permission like any other. The service authenticates the caller and checks that this person may approve this kind of action before it resumes the agent. Keep one rule per action: any employee may approve writing a file in their own folder, but only finance may approve an email to an external address. Forbid self-approval, so the person who asked for the action cannot approve it. In this folder, the normal example only accepts `APPROVE` typed in a real terminal (`sys.stdin.isatty()`), and the persisted example's `POST /requests/{id}/review` has no authentication yet.

## What happens to a request that waits for days?

It should expire, because an approval given today may rely on facts that changed since the proposal. Store the creation time and an expiry time, and let a periodic job reject expired requests and notify the requester. With a 48-hour limit, a request created on Monday at 09:00 expires on Wednesday at 09:00 (Monday 09:00 plus 2 × 24 hours). The persisted example keeps requests in PostgreSQL with no expiry; the normal example loses them when the terminal closes.

## If the service crashes right after the approval, can the action run twice?

Yes, unless the action is idempotent, meaning that running it twice leaves the same result as running it once. The persisted example resumes the agent and deletes the request in one PostgreSQL transaction, but the Filesystem MCP server writes the file outside that transaction. A crash in between leaves the request pending, and a second approval writes the same file again, which is harmless. A second email is not. Give each approved action an ID, record it as done, and check that record before executing; prefer services that accept an idempotency key.

## What should be kept for the audit?

Who proposed what, who approved or rejected it, when, and what was actually executed. Write that record before deleting the working state, in a table nobody can update. The persisted example deletes the LangGraph thread (`adelete_thread`) after the decision, so today nothing remains. `governed-decision-support` shows a hash-chained audit trail: each record includes a fingerprint of the previous one, so editing an old record breaks the chain.

## Does it work with several instances of the service?

The persisted version does, because the pending request lives in PostgreSQL and any instance can resume it by `thread_id`. The normal version keeps it as a Python object in one terminal. With several instances, two reviewers approving at the same moment could both resume the request. Claim it first with one SQL update that changes `status` from `pending` to `in_review` only if it is still `pending`; the second instance updates no row and answers "already being reviewed".

## When do you choose the in-memory version and when the persisted one?

| | Normal (in memory) | Persisted (PostgreSQL) |
| --- | --- | --- |
| The reviewer answers | Within seconds, in the same session | Minutes or days later, from anywhere |
| A restart | Loses the request | Keeps it |
| Extra infrastructure | None | A database |
| Typical use | A developer confirming a command | A business approval: a payment, an external email, a contract |

## Why pause before the tool call and not after the model's answer?

The tool call is where the effect happens, so pausing there shows the reviewer the exact arguments that will run. `HumanInTheLoopMiddleware` with `interrupt_on={"write_file": ...}` shows the real `path` and `content`. On approval, `Command(resume=...)` executes that saved call without asking the model again, so the model cannot change the text between the review and the write.

## How do you stop the agent from doing something that was not approved?

Give it only the tools it needs and check every call in code, because a prompt can be ignored or overridden by text inside the data. The persisted agent receives only `write_file` from the Filesystem MCP server. The normal example's `before_tool_call` hook allows exactly one `createGmailDraft` followed by one `sendGmailDraft` with the same draft ID and the recipient from the user's request; anything else raises `PermissionError`.

## How do you make the approval screen usable for a business user?

Show the action in business terms ("Write `invoice-42.txt` with this text"), why the agent proposes it and the data it used, with explicit approve, reject and edit buttons, in a web page or the team's chat. If editing is allowed, the edited arguments are what runs and what goes into the audit.
