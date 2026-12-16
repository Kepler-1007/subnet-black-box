"""Command-line interface.

  python -m blackbox demo                     offline incident replay + report
  python -m blackbox record --netuid 64       record live snapshots to SQLite
  python -m blackbox import-log v.log --uid 2 import a validator/miner log
  python -m blackbox analyze                  list detected anomalies
  python -m blackbox report --format html     export incident report
  python -m blackbox export-json              dump the whole store as JSON
  python -m blackbox serve --port 8765        tiny local web view of the report
"""
from __future__ import annotations

import argparse
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .alerts import resolve_url, send_alerts
from .detect import detect
from .logparse import parse_log_file
from .report import build_report, to_html, to_markdown
from .store import Store

DEFAULT_DB = "blackbox.db"


def _open(args) -> Store:
    return Store(args.db)


def _maybe_alert(args, anomalies, netuid) -> None:
    url = resolve_url(getattr(args, "webhook", None))
    if not url:
        return
    ok, msg = send_alerts(url, anomalies, netuid)
    print(f"Webhook alert {'sent' if ok else 'FAILED'}: {msg} ({url})",
          file=sys.stdout if ok else sys.stderr)


def cmd_demo(args) -> int:
    from .sample import NETUID, build_sample
    if Path(args.db).exists() and not args.keep:
        Path(args.db).unlink()
    store = _open(args)
    if not store.snapshots(NETUID):
        build_sample(store)
    report = build_report(store, NETUID)
    print(f"Offline replay: netuid {NETUID}, {report['snapshots']} snapshots, "
          f"blocks {report['from_block']}-{report['to_block']}")
    for a in report["anomalies"]:
        print(f"  [{a.kind}] block {a.block}: {a.title}")
    out = Path(args.out)
    out.write_text(to_markdown(report), encoding="utf-8")
    html_out = out.with_suffix(".html")
    html_out.write_text(to_html(report), encoding="utf-8")
    print(f"Reports written: {out} , {html_out}")
    _maybe_alert(args, report["anomalies"], NETUID)
    store.close()
    return 0


def cmd_record(args) -> int:
    from .recorder import record
    store = _open(args)
    try:
        record(store, args.netuid, network=args.network,
               interval=args.interval, count=args.count)
    except ImportError:
        print("bittensor SDK not installed. Run: pip install bittensor",
              file=sys.stderr)
        return 2
    store.close()
    return 0


def cmd_import_log(args) -> int:
    store = _open(args)
    events = parse_log_file(args.file, source_uid=args.uid)
    store.add_log_events(events)
    print(f"Imported {len(events)} log events from {args.file} (uid={args.uid})")
    store.close()
    return 0


def cmd_analyze(args) -> int:
    store = _open(args)
    anomalies = detect(store, args.netuid)
    if not anomalies:
        print("No anomalies detected.")
    for a in anomalies:
        print(f"[{a.kind}] block {a.block} uid {a.uid}: {a.title}\n    {a.detail}")
    _maybe_alert(args, anomalies, args.netuid)
    store.close()
    return 0


def cmd_report(args) -> int:
    store = _open(args)
    report = build_report(store, args.netuid)
    text = to_html(report) if args.format == "html" else to_markdown(report)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Report written: {args.out}")
    else:
        print(text)
    store.close()
    return 0


def cmd_export_json(args) -> int:
    store = _open(args)
    text = store.export_json(args.netuid)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"JSON written: {args.out}")
    else:
        print(text)
    store.close()
    return 0


def cmd_serve(args) -> int:
    store = _open(args)
    page = to_html(build_report(store, args.netuid)).encode()
    store.close()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *a):  # keep console quiet
            pass

    print(f"Serving report at http://127.0.0.1:{args.port} (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="blackbox", description=__doc__)
    p.add_argument("--db", default=DEFAULT_DB, help="SQLite store path")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="offline incident replay + report")
    d.add_argument("--out", default="incident-report.md")
    d.add_argument("--keep", action="store_true", help="keep existing db")
    d.add_argument("--webhook", default=None,
                   help="POST anomalies as JSON to this URL "
                        "(or set $BLACKBOX_WEBHOOK)")
    d.set_defaults(fn=cmd_demo)

    r = sub.add_parser("record", help="record live metagraph snapshots")
    r.add_argument("--netuid", type=int, required=True)
    r.add_argument("--network", default="finney")
    r.add_argument("--interval", type=float, default=72.0)
    r.add_argument("--count", type=int, default=1)
    r.set_defaults(fn=cmd_record)

    il = sub.add_parser("import-log", help="import a miner/validator log file")
    il.add_argument("file")
    il.add_argument("--uid", type=int, default=None)
    il.set_defaults(fn=cmd_import_log)

    a = sub.add_parser("analyze", help="detect anomalies in recorded data")
    a.add_argument("--netuid", type=int, default=None)
    a.add_argument("--webhook", default=None,
                   help="POST anomalies as JSON to this URL "
                        "(or set $BLACKBOX_WEBHOOK)")
    a.set_defaults(fn=cmd_analyze)

    rp = sub.add_parser("report", help="export incident report")
    rp.add_argument("--netuid", type=int, default=None)
    rp.add_argument("--format", choices=["md", "html"], default="md")
    rp.add_argument("--out", default=None)
    rp.set_defaults(fn=cmd_report)

    ej = sub.add_parser("export-json", help="export store as JSON")
    ej.add_argument("--netuid", type=int, default=None)
    ej.add_argument("--out", default=None)
    ej.set_defaults(fn=cmd_export_json)

    sv = sub.add_parser("serve", help="serve the HTML report locally")
    sv.add_argument("--netuid", type=int, default=None)
    sv.add_argument("--port", type=int, default=8765)
    sv.set_defaults(fn=cmd_serve)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
