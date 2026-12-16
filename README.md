# Subnet Black Box

**The flight recorder for Bittensor's AI agent infrastructure.**

Every subnet is a fleet of AI agents — miners serving models, validators
scoring them, weights and emissions settling who gets paid. When a
validator silently stops setting weights, or a miner's incentive collapses
overnight, the first question is always the same: *what happened, and
when?* By the time you look, the chain state that would answer it has
scrolled away — light nodes only keep recent blocks, and dashboards only
show you the present.

Subnet Black Box records your subnet the way a flight recorder records a
cockpit. It continuously snapshots the metagraph into a local SQLite store,
imports your miner/validator logs, aligns both onto one timeline, detects
the failure modes operators actually get paged for, alerts you over a
webhook, and exports an incident report you can hand to your team or a
subnet owner. Agent infrastructure you can't replay is agent infrastructure
you can't debug — Black Box makes every subnet incident replayable,
offline, from evidence you own.

## Who it's for / use cases

- **Subnet owners** — prove what happened on your subnet before you change
  hyperparameters or deregister anyone: "validator UID 2 hung at block
  9,000,300; here is the timeline."
- **Validators** — catch your own silent failures (hung process, dropped
  subtensor connection, frozen `last_update`) from recorded evidence, and
  get a webhook alert instead of discovering it from lost dividends.
- **Miners** — when incentive collapses, align the on-chain drop with your
  own log lines (CUDA OOM, axon unreachable, bad deploy) in one report
  instead of guessing which side broke.
- **Agent / subnet developers** — a local, queryable history of metagraph
  state and weight matrices for debugging scoring, incentive design, and
  weight-copying risk, without an archive node or a third-party API key.
- **Anyone investigating weight copying** — cluster validators whose weight
  vectors are near-identical, with the similarity evidence attached. A risk
  flag for investigation, never an accusation.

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
3. **Weight-vector similarity** — validators clustered by cosine
   similarity ≥ 0.98. This is a *risk flag* for possible weight copying,
   **not proof of misconduct**; honest validators can converge.

The HTML report includes per-UID incentive/emission sparklines (inline SVG,
no JavaScript, no CDN — the report stays one self-contained file) for every
UID named in an anomaly, so you see the shape of the collapse, not just two
numbers.

## Alerting (webhook)

```bash
python -m blackbox analyze --netuid 64 --webhook https://your-endpoint/hook
# or: export BLACKBOX_WEBHOOK=https://your-endpoint/hook
```

Detected anomalies are POSTed as one JSON payload
(`{"source": "subnet-black-box", "netuid": 64, "anomalies": [...]}`),
ready to feed a Slack/Discord incoming webhook, a Telegram bridge, or your
own router. Delivery failures are reported, never raised into the
detection path. Run `analyze` from cron/systemd next to your recorder and
you have paging for silent validator/miner failures.

## Verified on live chain data

Recorded against finney (SN64 / Chutes) with the `bittensor` SDK: 256
neurons and the full weight matrix per snapshot, analysed locally with no
API key. First real finding: **all 14 weight-setting validators on SN64
form one cluster with pairwise cosine similarity ≥ 0.9972** — exactly the
kind of signal that is invisible on a live dashboard and obvious in a
recording. (Risk flag only; see detector 3.)

## Architecture

```
blackbox/
  recorder.py   live snapshot capture via the Bittensor SDK (lazy import)
  store.py      SQLite store: snapshots, neuron state, weights, log events
  logparse.py   loguru-style log import + block alignment
  detect.py     anomaly detectors
  alerts.py     webhook alerting (JSON POST, stdlib urllib)
  report.py     Markdown/HTML incident report, timeline, SVG sparklines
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

## Status: implemented vs roadmap

Implemented and tested today: live snapshot recording (SDK-verified on
finney), log import + block alignment, three anomaly detectors, webhook
alerting, Markdown/HTML incident reports with sparklines, offline replay,
local web view, JSON export. Core is stdlib-only; the SDK is optional and
used solely for live recording.

Roadmap (not yet built):

- Taostats backfill for pre-recording history
- Bonds / childkey weight analysis
- Multi-subnet recording in one store, per-subnet alert routing
- Signed incident reports (evidence bundles a third party can verify)

## License

MIT
