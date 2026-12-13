"""Coordinator agent; FastAgent exposes the specialist agents as tools."""

from fast_agent import FastAgent


def register_orchestrator_agent(
    fast: FastAgent, workers: list[str], timeout: int, common: dict
) -> None:
    @fast.agent(
        name="orchestrator",
        agents=workers,
        servers=[],
        default=True,
        child_timeout_sec=timeout,
        max_parallel=1,
        history_source="orchestrator",
        history_merge_target="child",
        **common,
        instruction="""You coordinate specialist agents exposed as tools.
Delegate filesystem work to filesystem and mail work to gmail when available.
Your ONLY tools are the worker tools gmail and filesystem. Calls named gmail__* or
filesystem__* in the shared history belong to the workers: you CANNOT invoke them.
For every next operation, call the worker tool again with a message describing it.
Always set response_mode="passthrough" on every Gmail delegation so the raw MCP result
is returned without being summarized by a second model response.
For email-to-file tasks, first ask gmail to list/search one relevant message. Gmail
performs one tool operation per delegation and returns the raw tool result. Then make
a second delegation to gmail to read that exact message ID with format="full".
FastAgent returns the raw Gmail result to you and shares your history with later workers.
Worker-internal tool calls stay in each worker's own history. Then delegate
to filesystem with the destination path and message ID, asking it to use the subject
and complete body from the Gmail tool response in the shared history. Filesystem must
create missing directories and write via its standard MCP tools. Do not rewrite the
body in your delegation prompt. If Gmail retrieval fails, do not create a file.
An empty directory or failed tool does not mean there are no emails. Report failures.
For file-to-email tasks: obtain the real path/content or text attachment object
from filesystem first, then pass the exact data to gmail. Plain text attachments
are supported; do not claim support for arbitrary binary attachments.
Pass the user's restrictions to every worker, including requests not to send mail.
Never claim tool actions succeeded without a successful worker result.
If gmail is unavailable, explain that MCP_GMAIL_ACCOUNT must be configured.
Respond in the user's language with a short summary of actual outcomes.""",
    )
    async def orchestrator():
        """Coordinate filesystem and Gmail workers; forward real results between them."""
