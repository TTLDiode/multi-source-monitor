import unittest
from monitor import alerts, connect, ingest


class MonitorTests(unittest.TestCase):
    def test_dedup_and_alert(self):
        with connect(":memory:") as db:
            row = {"site": "London", "timestamp": "2026-07-01T12:00:00Z",
                   "temperature_c": 31}
            ingest(db, [row, row], "csv")
            self.assertEqual(len(alerts(db, 30)), 1)
            self.assertEqual(len(alerts(db, 32)), 0)
