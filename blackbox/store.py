"""SQLite storage for chain snapshots, weights and imported log events.

The black box records everything locally first. Analysis and reporting only
read from this store, so an incident can be replayed offline long after the
chain state that caused it has scrolled away (light nodes keep only recent
blocks).
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY,
    netuid INTEGER NOT NULL,
    block INTEGER NOT NULL,
    captured_at REAL NOT NULL,
    source TEXT NOT NULL DEFAULT 'chain'
);
CREATE TABLE IF NOT EXISTS neuron_state (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    uid INTEGER NOT NULL,
    hotkey TEXT, coldkey TEXT,
    active INTEGER, validator_permit INTEGER,
    stake REAL, rank REAL, trust REAL, consensus REAL,
    incentive REAL, emission REAL, dividends REAL, validator_trust REAL,
    last_update INTEGER,
    axon_ip TEXT, axon_port INTEGER,
    PRIMARY KEY (snapshot_id, uid)
);
CREATE TABLE IF NOT EXISTS weights (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    validator_uid INTEGER NOT NULL,
    miner_uid INTEGER NOT NULL,
    weight REAL NOT NULL,
    PRIMARY KEY (snapshot_id, validator_uid, miner_uid)
);
CREATE TABLE IF NOT EXISTS log_events (
    id INTEGER PRIMARY KEY,
    ts REAL, block INTEGER, level TEXT,
    source_uid INTEGER, message TEXT, raw TEXT
);
CREATE INDEX IF NOT EXISTS idx_snap_netuid_block ON snapshots(netuid, block);
CREATE INDEX IF NOT EXISTS idx_log_block ON log_events(block);
"""

NEURON_FIELDS = [
    "uid", "hotkey", "coldkey", "active", "validator_permit", "stake",
    "rank", "trust", "consensus", "incentive", "emission", "dividends",
    "validator_trust", "last_update", "axon_ip", "axon_port",
]


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # -- writing ---------------------------------------------------------
    def add_snapshot(self, netuid: int, block: int, neurons: list[dict],
                     weights: dict[int, dict[int, float]] | None = None,
                     source: str = "chain", captured_at: float | None = None) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO snapshots(netuid, block, captured_at, source) VALUES (?,?,?,?)",
            (netuid, block, captured_at if captured_at is not None else time.time(), source),
        )
        snap_id = cur.lastrowid
        cols = ",".join(NEURON_FIELDS)
        marks = ",".join("?" * (len(NEURON_FIELDS) + 1))
        cur.executemany(
            f"INSERT OR REPLACE INTO neuron_state(snapshot_id,{cols}) VALUES ({marks})",
            [(snap_id, *[n.get(f) for f in NEURON_FIELDS]) for n in neurons],
        )
        if weights:
            cur.executemany(
                "INSERT OR REPLACE INTO weights(snapshot_id, validator_uid, miner_uid, weight)"
                " VALUES (?,?,?,?)",
                [(snap_id, v, m, w) for v, row in weights.items() for m, w in row.items()],
            )
        self.conn.commit()
        return snap_id

    def add_log_events(self, events: list[dict]) -> int:
        self.conn.executemany(
            "INSERT INTO log_events(ts, block, level, source_uid, message, raw)"
            " VALUES (:ts,:block,:level,:source_uid,:message,:raw)",
            events,
        )
        self.conn.commit()
        return len(events)

    # -- reading ---------------------------------------------------------
    def snapshots(self, netuid: int | None = None) -> list[dict]:
        q = "SELECT * FROM snapshots"
        args: tuple = ()
        if netuid is not None:
            q += " WHERE netuid=?"
            args = (netuid,)
        q += " ORDER BY block"
        return [dict(r) for r in self.conn.execute(q, args)]

    def neurons(self, snapshot_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM neuron_state WHERE snapshot_id=? ORDER BY uid", (snapshot_id,))]

    def weights(self, snapshot_id: int) -> dict[int, dict[int, float]]:
        out: dict[int, dict[int, float]] = {}
        for r in self.conn.execute(
                "SELECT validator_uid, miner_uid, weight FROM weights WHERE snapshot_id=?",
                (snapshot_id,)):
            out.setdefault(r["validator_uid"], {})[r["miner_uid"]] = r["weight"]
        return out

    def log_events(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM log_events ORDER BY COALESCE(block, 0), ts")]

    def export_json(self, netuid: int | None = None) -> str:
        data = {"snapshots": [], "log_events": self.log_events()}
        for snap in self.snapshots(netuid):
            data["snapshots"].append({
                **snap,
                "neurons": self.neurons(snap["id"]),
                "weights": {str(k): {str(m): w for m, w in v.items()}
                            for k, v in self.weights(snap["id"]).items()},
            })
        return json.dumps(data, indent=2)
