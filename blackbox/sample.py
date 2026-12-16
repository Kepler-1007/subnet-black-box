"""Built-in offline incident replay.

A deterministic, self-contained sample incident (netuid 999, fictional) so
the full workflow — detect, align logs, generate report — can be demoed
with no network and no SDK:

  * Validator UID 2 hangs after block 9,000,300: its ``last_update`` freezes
    and its log shows connection errors, then silence.
  * Miner UID 7 crashes (CUDA OOM in its log) around block 9,000,800 and its
    incentive/emission collapse in the next snapshot.
  * Validators UID 1 and UID 3 submit near-identical weight vectors
    throughout (similarity risk flag).
"""
from __future__ import annotations

import random
from datetime import datetime, timezone

from .logparse import parse_log_text
from .store import Store

NETUID = 999
BASE_BLOCK = 9_000_000
STEP = 100          # blocks between snapshots (~20 min at 12 s/block)
N_SNAPSHOTS = 12
BASE_TS = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc).timestamp()


def _weights(rng: random.Random, miners: list[int], quality: dict[int, float],
             jitter: float = 0.05) -> dict[int, float]:
    raw = {m: max(quality[m] * rng.uniform(1 - jitter, 1 + jitter), 1e-6)
           for m in miners}
    total = sum(raw.values())
    return {m: v / total for m, v in raw.items()}


def build_sample(store: Store) -> None:
    rng = random.Random(42)
    validators = [0, 1, 2, 3]
    miners = list(range(4, 16))
    quality = {m: rng.uniform(0.3, 1.0) for m in miners}
    quality[7] = 0.95  # UID 7 is a top miner before it crashes
    pref_rng = {v: {m: rng.uniform(0.4, 1.6) for m in miners}
                for v in validators}

    for i in range(N_SNAPSHOTS):
        block = BASE_BLOCK + i * STEP
        ts = BASE_TS + i * STEP * 12
        crashed = i >= 8          # miner 7 down from snapshot 8
        hung = i >= 4             # validator 2 hung from snapshot 4
        neurons = []
        for uid in validators + miners:
            is_val = uid in validators
            if uid == 7 and crashed:
                incentive, emission = 0.004, 0.9
            elif is_val:
                incentive, emission = 0.0, 40.0
            else:
                incentive = quality[uid] * 0.08
                emission = quality[uid] * 120.0
            neurons.append({
                "uid": uid,
                "hotkey": f"5SampleHotkey{uid:02d}" + "x" * 32,
                "coldkey": f"5SampleColdkey{uid:02d}" + "y" * 31,
                "active": 0 if (uid == 7 and crashed) else 1,
                "validator_permit": int(is_val),
                "stake": 50000.0 if is_val else 120.0,
                "rank": 0.0 if is_val else quality[uid] * 0.1,
                "trust": 0.9 if is_val else quality[uid] * 0.8,
                "consensus": quality[uid] * 0.1 if not is_val else 0.0,
                "incentive": incentive,
                "emission": emission,
                "dividends": (0.02 if uid == 2 and hung else 0.18) if is_val else 0.0,
                "validator_trust": 0.99 if is_val else 0.0,
                # validator 2 last_update freezes at snapshot 3's block
                "last_update": (BASE_BLOCK + 3 * STEP) if uid == 2 and hung else block - 5,
                "axon_ip": None if is_val else f"203.0.113.{uid}",
                "axon_port": None if is_val else 8091,
            })
        # each honest validator has its own scoring preferences
        prefs = {v: {m: quality[m] * pref_rng[v][m] for m in miners}
                 for v in validators}
        w = {v: _weights(rng, miners, prefs[v]) for v in validators}
        # UID 3 mirrors UID 1 almost exactly (tiny jitter only)
        w[3] = _weights(rng, miners, w[1], jitter=0.02)
        if hung:
            w[2] = _weights(rng, miners, quality)  # stale copy still on chain
        store.add_snapshot(NETUID, block, neurons, w,
                           source="sample", captured_at=ts)

    log = """\
2026-12-16 10:58:11.102 | INFO     | validator:forward:88 - Set weights on chain at block: 9000300
2026-12-16 11:19:40.551 | WARNING  | validator:forward:91 - Subtensor connection timeout, retrying (1/5)
2026-12-16 11:21:02.870 | ERROR    | validator:forward:91 - Subtensor connection timeout, retrying (5/5)
2026-12-16 11:21:03.004 | ERROR    | validator:run:140 - Unhandled exception in main loop, process exiting
"""
    store.add_log_events(parse_log_text(log, source_uid=2))

    log7 = """\
2026-12-16 12:38:55.310 | INFO     | miner:forward:64 - Served 128 requests in last epoch, block: 9000700
2026-12-16 12:59:12.777 | ERROR    | miner:forward:64 - CUDA out of memory. Tried to allocate 2.20 GiB
2026-12-16 12:59:13.001 | ERROR    | miner:run:120 - Axon server stopped, restarting worker
2026-12-16 13:20:44.900 | WARNING  | miner:run:125 - Worker restart failed, GPU still OOM
"""
    store.add_log_events(parse_log_text(log7, source_uid=7))
