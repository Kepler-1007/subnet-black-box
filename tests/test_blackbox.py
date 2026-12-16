import tempfile
import unittest
from pathlib import Path

from blackbox.detect import detect
from blackbox.logparse import parse_log_text
from blackbox.report import build_report, to_html, to_markdown
from blackbox.sample import NETUID, build_sample
from blackbox.store import Store


class TestBlackBox(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "t.db")
        build_sample(self.store)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_sample_snapshots(self):
        snaps = self.store.snapshots(NETUID)
        self.assertEqual(len(snaps), 12)
        self.assertEqual(len(self.store.neurons(snaps[0]["id"])), 16)

    def test_detects_all_incident_types(self):
        kinds = {a.kind for a in detect(self.store, NETUID)}
        self.assertIn("stale_validator", kinds)
        self.assertIn("incentive_drop", kinds)
        self.assertIn("emission_drop", kinds)
        self.assertIn("weight_similarity", kinds)

    def test_report_and_timeline(self):
        report = build_report(self.store, NETUID)
        md = to_markdown(report)
        self.assertIn("Incident Report", md)
        self.assertIn("CUDA out of memory", md)      # log aligned in timeline
        self.assertIn("block estimated", md)          # ts-only logs placed
        self.assertIn("<html", to_html(report))

    def test_log_parser(self):
        events = parse_log_text(
            "2026-12-16 10:00:00.123 | INFO | miner:run:1 - ok block: 1234567\n"
            "garbage line\n", source_uid=7)
        self.assertEqual(events[0]["block"], 1234567)
        self.assertEqual(events[0]["level"], "INFO")
        self.assertIsNone(events[1]["block"])  # kept, not dropped

    def test_json_export(self):
        self.assertIn('"snapshots"', self.store.export_json(NETUID))


if __name__ == "__main__":
    unittest.main()
