from __future__ import annotations

import unittest

from kafka_watchmen.config import DetectionConfig
from kafka_watchmen.detection import detect_log_line, detect_message_error


class FakeMessage:
    def __init__(
        self,
        *,
        topic: str,
        value: bytes,
        key: bytes | None = None,
        partition: int = 0,
        offset: int = 1,
    ) -> None:
        self._topic = topic
        self._value = value
        self._key = key
        self._partition = partition
        self._offset = offset

    def topic(self) -> str:
        return self._topic

    def value(self) -> bytes:
        return self._value

    def key(self) -> bytes | None:
        return self._key

    def partition(self) -> int:
        return self._partition

    def offset(self) -> int:
        return self._offset


class DetectionTest(unittest.TestCase):
    def test_detects_json_error_level(self) -> None:
        message = FakeMessage(
            topic="orders",
            value=b'{"level":"ERROR","message":"payment write failed"}',
        )

        alert = detect_message_error(message, DetectionConfig())

        self.assertIsNotNone(alert)
        assert alert is not None
        self.assertEqual(alert["category"], "message-error")
        self.assertEqual(alert["metadata"]["topic"], "orders")
        self.assertIn("json field level=ERROR", alert["detail"])

    def test_detects_error_topic_even_with_plain_payload(self) -> None:
        message = FakeMessage(topic="orders.DLQ", value=b"dead letter payload")

        alert = detect_message_error(
            message,
            DetectionConfig(),
            error_topics=("orders.DLQ",),
        )

        self.assertIsNotNone(alert)
        assert alert is not None
        self.assertEqual(alert["source"], "kafka-topic")
        self.assertIn("error topic orders.DLQ", alert["detail"])

    def test_detects_log_keyword(self) -> None:
        alert = detect_log_line(
            "/tmp/server.log",
            "2026-09-06 ERROR LeaderNotAvailable for payments-0",
            42,
            DetectionConfig(),
        )

        self.assertIsNotNone(alert)
        assert alert is not None
        self.assertEqual(alert["source"], "kafka-log")
        self.assertEqual(alert["metadata"]["line_number"], 42)
