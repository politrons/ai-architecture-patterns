from __future__ import annotations

import unittest
from unittest.mock import patch

from kafka_watchmen.config import WatchmenConfig, expand_env


class ConfigTest(unittest.TestCase):
    def test_expand_env_supports_defaults(self) -> None:
        with patch.dict("os.environ", {"SMTP_PORT": "2525"}, clear=True):
            self.assertEqual(expand_env("${MISSING_SMTP_HOST:localhost}"), "localhost")
            self.assertEqual(expand_env("${SMTP_PORT:1025}"), "2525")

    def test_config_from_mapping_builds_kafka_and_email_settings(self) -> None:
        config = WatchmenConfig.from_mapping(
            {
                "kafka": {
                    "bootstrap_servers": "kafka-1:9092,kafka-2:9092",
                    "topics": ["orders"],
                    "error_topics": "orders.DLQ,orders.DLT",
                    "client_config": {"security.protocol": "SASL_SSL"},
                },
                "email": {
                    "enabled": True,
                    "to_address": "ops@example.com",
                    "smtp_port": "2525",
                },
                "logs": {
                    "loki": {
                        "enabled": True,
                        "base_url": "https://loki.example.test",
                        "query": '{cluster="payments"}',
                        "bearer_token": "secret",
                    }
                },
            }
        )

        self.assertEqual(config.kafka.bootstrap_servers, "kafka-1:9092,kafka-2:9092")
        self.assertEqual(
            config.kafka.all_consumer_topics(),
            ("orders", "orders.DLQ", "orders.DLT"),
        )
        self.assertEqual(config.kafka.base_client_config()["security.protocol"], "SASL_SSL")
        self.assertTrue(config.email.enabled)
        self.assertEqual(config.email.to_addresses, ("ops@example.com",))
        self.assertEqual(config.email.smtp_port, 2525)
        self.assertTrue(config.logs.loki.enabled)
        self.assertEqual(config.logs.loki.query, '{cluster="payments"}')
        self.assertTrue(config.sanitized()["logs"]["loki"]["bearer_token"])
