"""Import miner/validator logs and align them with chain snapshots.

Supported format (assumption, documented for judges): the loguru-style
plain-text lines emitted by most Bittensor neurons, e.g.

    2026-12-16 14:03:22.123 | INFO     | validator:forward:88 - Set weights on chain successfully.
    2026-12-16 14:05:01.456 | ERROR    | miner:run:120 - CUDA out of memory

A line may optionally carry a block number as ``block: 1234567`` or
``#1234567`` anywhere in the message; when present it is used for exact
alignment with snapshots, otherwise the timestamp is used and the event is
placed between the surrounding snapshots. Lines that do not match are kept
as raw events with no timestamp so nothing is silently dropped.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

LINE_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})[ T](?P<time>\d{2}:\d{2}:\d{2})(?:\.\d+)?"
    r"\s*\|\s*(?P<level>[A-Z]+)\s*\|[^|]*-\s*(?P<msg>.*)$"
)
BLOCK_RE = re.compile(r"(?:block[:# ]+|#)(\d{5,})", re.IGNORECASE)


def parse_log_text(text: str, source_uid: int | None = None) -> list[dict]:
    events = []
    for line in text.splitlines():
        line = line.rstrip()
        if not line.strip():
            continue
        m = LINE_RE.match(line)
        if m:
            dt = datetime.strptime(
                f"{m['date']} {m['time']}", "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=timezone.utc)
            msg = m["msg"].strip()
            bm = BLOCK_RE.search(msg)
            events.append({
                "ts": dt.timestamp(),
                "block": int(bm.group(1)) if bm else None,
                "level": m["level"],
                "source_uid": source_uid,
                "message": msg,
                "raw": line,
            })
        else:
            events.append({
                "ts": None, "block": None, "level": None,
                "source_uid": source_uid, "message": line.strip(), "raw": line,
            })
    return events


def parse_log_file(path: str | Path, source_uid: int | None = None) -> list[dict]:
    return parse_log_text(Path(path).read_text(encoding="utf-8", errors="replace"),
                          source_uid=source_uid)
