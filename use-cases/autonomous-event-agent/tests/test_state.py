from __future__ import annotations

import unittest

from kafka_watchmen.state import dedupe_alerts, empty_state


class StateTest(unittest.TestCase):
    def test_dedupe_alerts_suppresses_repeated_fingerprint(self) -> None:
        state = empty_state()
        alert = {"id": "a1", "fingerprint": "same"}

        first, first_suppressed = dedupe_alerts([alert], state, 300, 10)
        second, second_suppressed = dedupe_alerts([alert], state, 300, 10)

        self.assertEqual(first, [alert])
        self.assertEqual(first_suppressed, 0)
        self.assertEqual(second, [])
        self.assertEqual(second_suppressed, 1)
