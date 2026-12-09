from __future__ import annotations

import asyncio
import unittest

from kafka_watchmen.kafka_mcp import mcp as kafka_mcp
from kafka_watchmen.mail_mcp import mcp as mail_mcp


class McpSurfaceTest(unittest.TestCase):
    def test_servers_expose_only_agent_tools(self) -> None:
        kafka_tools = asyncio.run(kafka_mcp.list_tools())
        mail_tools = asyncio.run(mail_mcp.list_tools())

        self.assertEqual([tool.name for tool in kafka_tools], ["scan_once"])
        self.assertEqual([tool.name for tool in mail_tools], ["send_alert_email"])
