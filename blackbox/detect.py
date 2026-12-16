"""Anomaly detection over recorded snapshots.

Three detectors, matching what operators actually get paged for:

1. ``stale_validator``   a validator whose ``last_update`` stops advancing
   while the chain moves on (crashed / hung / disconnected validator).
2. ``incentive_drop`` / ``emission_drop``  a miner whose incentive or
   emission collapses between consecutive snapshots (bad deploy, OOM,
   axon unreachable, ...).
3. ``weight_similarity`` two validators whose weight vectors are nearly
   identical. This only flags a *risk* worth investigating (possible weight
   copying); it is not proof of cheating — honest validators scoring the
   same miners can legitimately converge.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .store import Store


@dataclass
class Anomaly:
    kind: str
    uid: int
    block: int
    title: str
    detail: str
    evidence: dict = field(default_factory=dict)


def _cosine(a: dict[int, float], b: dict[int, float]) -> float:
    keys = set(a) | set(b)
    dot = sum(a.get(k, 0.0) * b.get(k, 0.0) for k in keys)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def detect(store: Store, netuid: int | None = None,
           stale_blocks: int = 720, drop_ratio: float = 0.5,
           similarity: float = 0.98) -> list[Anomaly]:
    snaps = store.snapshots(netuid)
    anomalies: list[Anomaly] = []
    if not snaps:
        return anomalies
    history = [(s, {n["uid"]: n for n in store.neurons(s["id"])}) for s in snaps]

    # 1. stale validators: last_update frozen while blocks advance
    reported_stale: set[int] = set()
    for snap, neurons in history:
        for uid, n in neurons.items():
            # active filter: subnets carry long-dead permit slots whose
            # last_update is millions of blocks behind; they are not incidents
            if not n["validator_permit"] or not n["active"] or n["last_update"] is None:
                continue
            lag = snap["block"] - n["last_update"]
            if lag > stale_blocks and uid not in reported_stale:
                reported_stale.add(uid)
                anomalies.append(Anomaly(
                    kind="stale_validator", uid=uid, block=snap["block"],
                    title=f"Validator UID {uid} stopped updating weights",
                    detail=(f"last_update stuck at block {n['last_update']} "
                            f"({lag} blocks behind chain head {snap['block']}, "
                            f"threshold {stale_blocks})."),
                    evidence={"last_update": n["last_update"], "lag_blocks": lag,
                              "dividends": n["dividends"], "stake": n["stake"]},
                ))

    # 2. incentive / emission collapse between consecutive snapshots
    for (s0, prev), (s1, cur) in zip(history, history[1:]):
        for uid, n in cur.items():
            p = prev.get(uid)
            if not p:
                continue
            for metric in ("incentive", "emission"):
                before, after = p[metric] or 0.0, n[metric] or 0.0
                if before > 0 and after <= before * (1 - drop_ratio):
                    anomalies.append(Anomaly(
                        kind=f"{metric}_drop", uid=uid, block=s1["block"],
                        title=f"UID {uid} {metric} collapsed "
                              f"{before:.4g} -> {after:.4g}",
                        detail=(f"{metric} fell {(1 - after / before) * 100:.0f}% "
                                f"between block {s0['block']} and {s1['block']}."),
                        evidence={"before": before, "after": after,
                                  "from_block": s0["block"], "to_block": s1["block"]},
                    ))

    # 3. near-identical validator weight vectors (risk flag only).
    # Reported as clusters: on real subnets one operator may run many
    # validators with identical weights, and pair-by-pair reporting drowns
    # the signal (SN64 alone yields ~90 similar pairs).
    reported_clusters: set[frozenset] = set()
    for snap in snaps:
        w = store.weights(snap["id"])
        uids = sorted(w)
        parent = {u: u for u in uids}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        min_sim: dict[int, float] = {}
        for i, a in enumerate(uids):
            for b in uids[i + 1:]:
                sim = _cosine(w[a], w[b])
                if sim >= similarity:
                    ra, rb = find(a), find(b)
                    if ra != rb:
                        parent[rb] = ra
                    root = find(a)
                    min_sim[root] = min(min_sim.get(root, 1.0), sim)
        clusters: dict[int, list[int]] = {}
        for u in uids:
            clusters.setdefault(find(u), []).append(u)
        for root, members in clusters.items():
            if len(members) < 2 or frozenset(members) in reported_clusters:
                continue
            reported_clusters.add(frozenset(members))
            sim = min_sim.get(root, similarity)
            anomalies.append(Anomaly(
                kind="weight_similarity", uid=members[0], block=snap["block"],
                title=(f"{len(members)} validators share near-identical weight "
                       f"vectors (UIDs {members}, min similarity {sim:.4f})"),
                detail=("Cosine similarity above threshold. Risk flag only: "
                        "possible weight copying or one operator running many "
                        "validators, but honest convergence is also possible. "
                        "Investigate before concluding."),
                evidence={"uids": members, "min_cosine_similarity": round(sim, 6)},
            ))

    anomalies.sort(key=lambda a: (a.block, a.kind, a.uid))
    return anomalies
