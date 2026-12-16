"""Alert webhooks: POST detected anomalies as JSON to a configured URL.

Stdlib only (urllib). The payload is deliberately small and stable so it can
feed Slack/Discord incoming webhooks, a Telegram bot bridge, PagerDuty-style
routers, or a plain HTTP endpoint an operator runs next to their validator:

    {
      "source": "subnet-black-box",
      "netuid": 64,
      "anomalies": [
        {"kind": "stale_validator", "uid": 2, "block": 9001100,
         "title": "...", "detail": "...", "evidence": {...}}
      ]
    }

Delivery failures are reported to the caller, never raised into the
detection path: alerting must not break recording or analysis.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .detect import Anomaly

ENV_VAR = "BLACKBOX_WEBHOOK"


def anomaly_to_dict(a: Anomaly) -> dict:
    return {"kind": a.kind, "uid": a.uid, "block": a.block,
            "title": a.title, "detail": a.detail, "evidence": a.evidence}


def build_payload(anomalies: list[Anomaly],
                  netuid: int | None = None) -> dict:
    return {"source": "subnet-black-box", "netuid": netuid,
            "anomalies": [anomaly_to_dict(a) for a in anomalies]}


def resolve_url(explicit: str | None = None) -> str | None:
    """Explicit flag wins; otherwise fall back to $BLACKBOX_WEBHOOK."""
    return explicit or os.environ.get(ENV_VAR) or None


def post_webhook(url: str, payload: dict, timeout: float = 10.0) -> tuple[bool, str]:
    """POST payload as JSON. Returns (ok, message); never raises."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={"Content-Type": "application/json",
                 "User-Agent": "subnet-black-box"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300, f"HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except (urllib.error.URLError, OSError, ValueError) as e:
        return False, str(e)


def send_alerts(url: str, anomalies: list[Anomaly],
                netuid: int | None = None) -> tuple[bool, str]:
    """Send one webhook POST covering all anomalies. No-op when empty."""
    if not anomalies:
        return True, "no anomalies, nothing sent"
    return post_webhook(url, build_payload(anomalies, netuid))
