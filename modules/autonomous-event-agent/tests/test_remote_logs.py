from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from kafka_watchmen.config import DetectionConfig, LogConfig, LokiConfig
from kafka_watchmen.remote_logs import scan_loki
from kafka_watchmen.state import empty_state


class UrlOpenResponseTestDouble:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> UrlOpenResponseTestDouble:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


class RemoteLogsTest(unittest.TestCase):
    @patch("kafka_watchmen.remote_logs.time.time_ns", return_value=20_000_000_000)
    @patch("kafka_watchmen.remote_logs.urlopen")
    def test_loki_log_error_is_detected(self, mocked_urlopen, _mocked_time) -> None:
        mocked_urlopen.return_value = UrlOpenResponseTestDouble(
            {
                "status": "success",
                "data": {
                    "result": [
                        {
                            "stream": {"job": "kafka", "broker": "broker-1"},
                            "values": [
                                [
                                    "19000000000",
                                    "ERROR InvalidReplicationFactorException",
                                ]
                            ],
                        }
                    ]
                },
            }
        )
        logs = LogConfig(
            start_at_end=False,
            loki=LokiConfig(
                enabled=True,
                base_url="https://loki.example.test",
            ),
        )

        alerts, scanned_lines = scan_loki(logs, DetectionConfig(), empty_state())

        self.assertEqual(scanned_lines, 1)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["source"], "kafka-log")
        self.assertEqual(alerts[0]["metadata"]["loki_labels"]["broker"], "broker-1")

    @patch("kafka_watchmen.remote_logs.time.time_ns", return_value=20_000_000_000)
    @patch("kafka_watchmen.remote_logs.urlopen")
    def test_first_scan_can_start_at_end(self, mocked_urlopen, _mocked_time) -> None:
        state = empty_state()
        logs = LogConfig(
            start_at_end=True,
            loki=LokiConfig(enabled=True, base_url="https://loki.example.test"),
        )

        alerts, scanned_lines = scan_loki(logs, DetectionConfig(), state)

        self.assertEqual(alerts, [])
        self.assertEqual(scanned_lines, 0)
        mocked_urlopen.assert_not_called()
        self.assertEqual(next(iter(state["remote_log_cursors"].values())), 20_000_000_000)
