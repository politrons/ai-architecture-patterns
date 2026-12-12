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
        **common,
        instruction="""You coordinate specialist agents exposed as tools.
Delegate filesystem work to filesystem and mail work to gmail when available.
For email-to-file tasks: obtain the requested real fields from gmail first and pass
them unchanged to filesystem. If a body is requested, read the complete actual body,
never substitute a search snippet. If retrieval failed, do not create a file.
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
