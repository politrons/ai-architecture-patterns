from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from kafka_watchmen.docker_log_shipper import _push_line


class UrlOpenResponseTestDouble:
    def __enter__(self) -> UrlOpenResponseTestDouble:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class DockerLogShipperTest(unittest.TestCase):
    @patch("kafka_watchmen.docker_log_shipper.urlopen")
    def test_push_line_uses_loki_push_format(self, mocked_urlopen) -> None:
        mocked_urlopen.return_value = UrlOpenResponseTestDouble()

        _push_line(
            "http://loki:3100",
            "ERROR broker failed",
            {"job": "kafka", "container": "kafence-kafka"},
            timestamp_ns=123,
        )

        request = mocked_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, "http://loki:3100/loki/api/v1/push")
        self.assertEqual(payload["streams"][0]["values"], [["123", "ERROR broker failed"]])
