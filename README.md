# Subnet Black Box

**Incident replay and log forensics for Bittensor subnet operators.**

When a validator silently stops setting weights, or a miner's incentive
collapses overnight, the first question is always the same: *what happened,
and when?* By the time you look, the chain state that would answer it has
scrolled away — light nodes only keep recent blocks, and dashboards only
show you the present.

Subnet Black Box is a flight recorder for your subnet. It continuously
records metagraph snapshots into a local SQLite store, imports your
miner/validator logs, aligns both onto one timeline, detects the failure
modes operators actually get paged for, and exports an incident report you
can hand to your team or a subnet owner.

## Why not just a dashboard?

Dashboards (health scores, charts, leaderboards) answer "how is the subnet
doing **now**?" Black Box answers "what happened **then**, and what's the
evidence?" — the difference between a speedometer and a flight recorder:

| | Health dashboard | Subnet Black Box |
|---|---|---|
| Data | Live chain state | Locally recorded history |
| Logs | Not involved | Imported and aligned with chain events |
| Output | Charts | Incident report with timeline + evidence |
| Offline | No | Full replay from the local store |

## Quick start (offline demo, no dependencies)

Requires Python ≥ 3.10, standard library only:

```bash
python -m blackbox demo
```

This replays a built-in sample incident — a validator that hangs, a miner
that crashes with CUDA OOM, and two validators with near-identical weight
vectors — then writes `incident-report.md` and `incident-report.html`:

```
Offline replay: netuid 999, 12 snapshots, blocks 9000000-9001100
  [weight_similarity] block 9000000: 2 validators share near-identical weight vectors (UIDs [1, 3], min similarity 0.9999)
  [emission_drop] block 9000800: UID 7 emission collapsed 114 -> 0.9
  [incentive_drop] block 9000800: UID 7 incentive collapsed 0.076 -> 0.004
  [stale_validator] block 9001100: Validator UID 2 stopped updating weights
```

## Recording live chain data

```bash
pip install bittensor          # only needed for live recording
python -m blackbox record --netuid 64 --count 100 --interval 72
```

Each snapshot stores, for every UID: stake, rank, trust, consensus,
incentive, emission, dividends, validator trust, `last_update`, axon
endpoint, plus the full validator→miner weight matrix. Verified against
finney with `bittensor` SDK 11.3.12.

## Importing logs

```bash
python -m blackbox import-log validator.log --uid 2
```

Supports the loguru-style format most Bittensor neurons emit:

```
2026-12-16 14:03:22.123 | INFO     | validator:forward:88 - Set weights on chain at block: 9733054
```

If a line carries a block number (`block: N` or `#N`) it is aligned
exactly; otherwise its block is estimated from the timestamp against the
recorded snapshots. Unparseable lines are kept, never dropped.

## Analysis and reports

```bash
python -m blackbox analyze                    # list anomalies
python -m blackbox report --format html --out report.html
python -m blackbox export-json --out dump.json
python -m blackbox serve --port 8765          # local web view of the report
```

Detectors:

1. **Stale validator** — `last_update` frozen while the chain advances
   (crashed / hung / disconnected validator).
2. **Incentive / emission collapse** — a miner's incentive or emission
   drops ≥ 50% between consecutive snapshots.
3. **Weight-vector similarity** — two validators with cosine similarity
   ≥ 0.98. This is a *risk flag* for possible weight copying, **not proof
   of misconduct**; honest validators can converge.

## Architecture

```
blackbox/
  recorder.py   live snapshot capture via the Bittensor SDK (lazy import)
  store.py      SQLite store: snapshots, neuron state, weights, log events
  logparse.py   loguru-style log import + block alignment
  detect.py     anomaly detectors
  report.py     Markdown/HTML incident report, unified chain+log timeline
  sample.py     deterministic offline incident for demo/replay
  cli.py        demo / record / import-log / analyze / report / serve
```

Core analysis, reporting and the offline demo use only the Python standard
library; the Bittensor SDK is an optional dependency used solely for live
recording.

## Tests

```bash
python -m unittest discover -s tests
```

## Roadmap

- Alerting hooks (webhook / Telegram) on new anomalies
- Taostats backfill for pre-recording history
- Per-UID metric sparklines in the HTML report
- Bonds / childkey weight analysis

## License

MIT
