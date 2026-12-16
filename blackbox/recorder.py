"""Record live metagraph snapshots from chain into the local store.

Uses the Bittensor Python SDK (``pip install bittensor``, verified against
11.3.12). The SDK is imported lazily so the offline replay demo, log import,
analysis and reporting work with the standard library alone.

Data read per snapshot (all verified against finney / SN64):
  - ``Subtensor.block``                  current block height
  - ``Subtensor.neurons.all(netuid)``    uid, hotkey/coldkey, active,
    validator_permit, last_update, total_stake, and ``raw`` with rank,
    trust, consensus, incentive, emission, dividends, validator_trust,
    axon_info (rank/trust/consensus/incentive/dividends are u16-scaled,
    emission/stake are in rao; both are normalised here)
  - ``Subtensor.weights.weights(netuid)``  {validator_uid: {miner_uid: w}}
"""
from __future__ import annotations

import ipaddress
import time

from .store import Store

U16 = 65535.0
RAO = 1e9


def _axon_ip(raw_ip: int) -> str | None:
    if not raw_ip:
        return None
    try:
        return str(ipaddress.ip_address(raw_ip))
    except ValueError:
        return str(raw_ip)


def fetch_snapshot(netuid: int, network: str = "finney") -> tuple[int, list[dict], dict]:
    """Fetch one snapshot from chain. Returns (block, neurons, weights)."""
    import bittensor as bt  # lazy: optional dependency

    st = bt.Subtensor(network=network)
    block = int(st.block)
    neurons = []
    for n in st.neurons.all(netuid=netuid):
        raw = getattr(n, "raw", {}) or {}
        stake = getattr(n, "total_stake", None)
        axon = raw.get("axon_info") or {}
        neurons.append({
            "uid": n.uid,
            "hotkey": n.hotkey,
            "coldkey": n.coldkey,
            "active": int(bool(n.active)),
            "validator_permit": int(bool(n.validator_permit)),
            "stake": (stake.rao / RAO) if stake is not None else None,
            "rank": (raw.get("rank") or 0) / U16,
            "trust": (raw.get("trust") or 0) / U16,
            "consensus": (raw.get("consensus") or 0) / U16,
            "incentive": (raw.get("incentive") or 0) / U16,
            "emission": (raw.get("emission") or 0) / RAO,
            "dividends": (raw.get("dividends") or 0) / U16,
            "validator_trust": (raw.get("validator_trust") or 0) / U16,
            "last_update": n.last_update,
            "axon_ip": _axon_ip(axon.get("ip") or 0),
            "axon_port": axon.get("port") or None,
        })
    weights = st.weights.weights(netuid=netuid) or {}
    weights = {int(v): {int(m): float(w) for m, w in row.items()}
               for v, row in weights.items()}
    return block, neurons, weights


def record(store: Store, netuid: int, network: str = "finney",
           interval: float = 72.0, count: int = 1) -> list[int]:
    """Record ``count`` snapshots, ``interval`` seconds apart (~6 blocks at
    the default 72 s, since Bittensor blocks are ~12 s)."""
    ids = []
    for i in range(count):
        block, neurons, weights = fetch_snapshot(netuid, network)
        snap_id = store.add_snapshot(netuid, block, neurons, weights, source="chain")
        ids.append(snap_id)
        print(f"[record] netuid={netuid} block={block} neurons={len(neurons)} "
              f"validators_with_weights={len(weights)} snapshot_id={snap_id}")
        if i + 1 < count:
            time.sleep(interval)
    return ids
