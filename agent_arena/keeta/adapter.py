from __future__ import annotations

from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash


def build_anchor_payload(payload: dict[str, Any]) -> dict[str, Any]:
    canonical = dict(payload)
    return {"payload": canonical, "payload_hash": canonical_json_hash(canonical)}


def submit_anchor_placeholder(anchor_event: dict[str, Any]) -> dict[str, Any]:
    # Local-only placeholder: no network call, no tx submission.
    out = dict(anchor_event)
    out["tx_status"] = "NOT_SUBMITTED"
    out["tx_hash"] = None
    return out

