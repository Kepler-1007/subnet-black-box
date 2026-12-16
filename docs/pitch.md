# Subnet Black Box — Pitch

**The flight recorder for Bittensor's AI agent infrastructure.**
Track: AI Agent Infrastructure · 2026 Bittensor Global Hackathon

## Problem

A subnet is a fleet of AI agents whose work is settled on-chain: miners
serve, validators score, weights and emissions decide who gets paid. When
something breaks — a validator hangs, a miner's incentive collapses, weights
look copied — operators ask *what happened, and when?* and nobody can
answer. Light nodes keep only recent blocks; dashboards show only the
present; miner/validator logs live on machines nobody correlated with chain
state. Incidents are debugged from memory and screenshots, disputes about
weight copying are argued without evidence, and silent failures are
discovered from lost income.

## Solution

Subnet Black Box records a subnet locally and makes every incident
replayable:

- **Record** — metagraph snapshots (stake, trust, incentive, emission,
  `last_update`, axons, full weight matrix) into local SQLite, on a
  schedule, via the Bittensor SDK.
- **Align** — import miner/validator logs (loguru format) and merge them
  with chain events onto one block-ordered timeline.
- **Detect** — three detectors for the failures operators get paged for:
  stale validators, incentive/emission collapse, and near-identical
  validator weight vectors (clustered, similarity evidence attached).
- **Alert** — webhook POST of anomalies as JSON; page yourself before
  dividends do.
- **Report** — one-command Markdown/HTML incident report: anomaly cards,
  per-UID metric sparklines, unified chain+log timeline, raw evidence.
  Single self-contained file, works offline.

Core is Python standard library only; the SDK is an optional dependency for
live recording. The full workflow demos offline in one command:
`python -m blackbox demo`.

## Proof it works on real data

Verified against finney, recording SN64 (Chutes): 256 neurons and the full
weight matrix per snapshot, no API key. First finding: **all 14
weight-setting validators on SN64 form a single cluster with pairwise
cosine similarity ≥ 0.9972** — a signal invisible on any live dashboard,
obvious in a recording. We report it as a risk flag, not an accusation:
honest convergence is possible, and that distinction is built into the tool.

## Differentiation

Health dashboards answer "how is the subnet doing **now**?" Black Box
answers "what happened **then**, and what's the evidence?" — speedometer vs
flight recorder. Specifically: locally owned history instead of live state,
logs as first-class evidence aligned to blocks, incident reports instead of
charts, full offline replay, and weight-similarity clustering with evidence
instead of vibes. No archive node, no third-party API key, no hosted
service holding your operational data.

## Target users

Subnet owners (evidence before hyperparameter changes or deregistrations),
validators (catch silent self-failures, webhook paging), miners (align an
incentive collapse with their own logs), and agent/subnet developers
debugging scoring and incentive design against recorded history.

## Go-to-market

Open source (MIT), zero-dependency core, one-command demo — adoption friction
near zero. Land with validators and subnet owners who already run always-on
machines: "run the recorder next to your validator" is the entire pitch.
Grow through incident post-mortems shared with Black Box reports attached,
subnet-owner referrals, and hackathon/community visibility. Later: hosted
multi-subnet recording and signed evidence bundles for disputes, where a
paid tier makes sense; the local recorder stays free.

## Roadmap

Implemented today: recording, log alignment, three detectors, webhook
alerting, reports with sparklines, offline replay, local web view, JSON
export — all tested. Next: Taostats backfill for pre-recording history,
bonds/childkey weight analysis, multi-subnet recording with per-subnet
alert routing, signed incident reports a third party can verify.

## Ask

Judge it by the demo: one offline command replays an incident end-to-end,
and the same code already found a real signal on SN64. Agent infrastructure
you can't replay is infrastructure you can't debug. Black Box is the
recorder.
