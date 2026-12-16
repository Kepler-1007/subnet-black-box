import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from blackbox.alerts import build_payload, post_webhook, send_alerts
from blackbox.detect import detect
from blackbox.logparse import parse_log_text
from blackbox.report import build_report, sparkline, to_html, to_markdown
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

    def test_sparklines_in_html_report(self):
        report = build_report(self.store, NETUID)
        self.assertTrue(report["series"])               # UIDs from anomalies
        uid7 = next(s for s in report["series"] if s["uid"] == 7)
        self.assertEqual(len(uid7["incentive"]), 12)     # one point/snapshot
        self.assertLess(uid7["incentive"][-1], uid7["incentive"][0])
        page = to_html(report)
        self.assertIn("<svg", page)
        self.assertIn("<polyline", page)
        self.assertIn("Metric history", page)
        self.assertIn("not enough data", sparkline([1.0]))

    def test_webhook_payload_and_delivery(self):
        anomalies = detect(self.store, NETUID)
        payload = build_payload(anomalies, NETUID)
        self.assertEqual(payload["source"], "subnet-black-box")
        self.assertEqual(len(payload["anomalies"]), len(anomalies))
        self.assertIn("evidence", payload["anomalies"][0])

        received = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                received["body"] = self.rfile.read(
                    int(self.headers["Content-Length"]))
                received["type"] = self.headers.get("Content-Type")
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/hook"
            ok, _ = send_alerts(url, anomalies, NETUID)
            self.assertTrue(ok)
        finally:
            server.shutdown()
            server.server_close()
        sent = json.loads(received["body"])
        self.assertEqual(sent["netuid"], NETUID)
        self.assertEqual(received["type"], "application/json")

    def test_webhook_failure_never_raises(self):
        ok, _ = post_webhook("http://127.0.0.1:1/hook", {"x": 1}, timeout=2)
        self.assertFalse(ok)
        ok, msg = send_alerts("http://127.0.0.1:1/hook", [], NETUID)
        self.assertTrue(ok)                              # empty = no-op
        self.assertIn("nothing sent", msg)


if __name__ == "__main__":
    unittest.main()
