"""Check the read-only Gmail worker without calling Gmail."""

import asyncio
from types import SimpleNamespace

import pytest

from gmail_agent import check_mailbox


@pytest.mark.parametrize(
    "account,mailbox,allowed",
    [("work", "me", True), ("other", "me", False), ("work", "other", False)],
)
def test_mailbox_scope(account, mailbox, allowed):
    # Test doubles for the runner and a single model tool request.
    config = SimpleNamespace(orchestrator={"gmail_account": "work"})
    runner = SimpleNamespace(
        agent=SimpleNamespace(context=SimpleNamespace(config=config))
    )
    params = SimpleNamespace(arguments={"account": account, "delegateFor": mailbox})
    message = SimpleNamespace(tool_calls={"1": SimpleNamespace(params=params)})
    if allowed:
        asyncio.run(check_mailbox(runner, message))
    else:
        with pytest.raises(PermissionError):
            asyncio.run(check_mailbox(runner, message))
