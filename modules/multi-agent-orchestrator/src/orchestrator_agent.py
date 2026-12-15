"""Coordinator agent; FastAgent exposes the specialist agents as tools."""

from fast_agent import FastAgent


def register_orchestrator_agent(fast: FastAgent, timeout: int, common: dict) -> None:
    @fast.agent(
        name="orchestrator",
        agents=["filesystem", "gmail"],
        servers=[],
        default=True,
        child_timeout_sec=timeout,
        max_parallel=1,
        history_source="orchestrator",
        history_merge_target="child",
        **common,
        # instruction tells the coordinator's model how to choose and sequence workers.
        instruction="""You coordinate specialist agents exposed as tools.
Delegate filesystem work to filesystem and mail work to gmail.
Your ONLY tools are the worker tools gmail and filesystem. Calls named gmail__* or
filesystem__* in the shared history belong to the workers: you CANNOT invoke them.
For every next operation, call the worker tool again with a message describing it.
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
Gmail is read-only. Decline requests to create drafts or send email.
Pass the user's restrictions to every worker.
Never claim tool actions succeeded without a successful worker result.
If the user requests exact file text, ask filesystem to return the actual text and
relay it verbatim, without a summary or formatting. Otherwise give a short summary
of actual outcomes in the user's language.""",
    )
    async def orchestrator():
        """Coordinate Gmail and filesystem tasks, including saving emails to files."""

    # A parent agent would see this description if it used the coordinator as a tool.
    fast.agents["orchestrator"]["config"].description = orchestrator.__doc__
