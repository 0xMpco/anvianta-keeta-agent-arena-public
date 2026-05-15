from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_anchor import KeetaProofAnchorV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file
from agent_arena.keeta.adapter import build_anchor_payload, submit_anchor_placeholder
from agent_arena.storage.jsonl_store import read_jsonl


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_keeta_anchor_event(
    *,
    manifest_path: Path,
    chain_path: Path,
    chain_validation_path: Path,
    environment: str = "local_spec",
    anchor_type: str = "ROUND_MANIFEST",
) -> KeetaProofAnchorV1:
    manifest = _load_json(manifest_path)
    chain_validation = _load_json(chain_validation_path)
    chain_entries = read_jsonl(chain_path)
    latest_index = (len(chain_entries) - 1) if chain_entries else None
    latest_chain_hash = str(chain_validation.get("latest_round_manifest_hash") or "") or None

    payload_core = {
        "project": "ANVIANTA",
        "arena_mode": manifest.get("arena_mode"),
        "round_id": manifest.get("round_id"),
        "round_manifest_hash": manifest.get("round_manifest_hash"),
        "manifest_chain_latest_hash": latest_chain_hash,
        "manifest_chain_index": latest_index,
        "chain_validation_status": chain_validation.get("status"),
        "timestamp": manifest.get("generated_at"),
        "proof_version": "v1",
    }
    payload_built = build_anchor_payload(payload_core)
    event = {
        "schema_version": "agent_arena.keeta_anchor.v1",
        "network": "KEETA",
        "environment": environment,
        "anchor_type": anchor_type,
        "round_id": manifest.get("round_id"),
        "round_manifest_hash": manifest.get("round_manifest_hash"),
        "manifest_chain_latest_hash": latest_chain_hash,
        "manifest_chain_index": latest_index,
        "source_manifest_path": str(manifest_path),
        "source_manifest_sha256": sha256_file(manifest_path),
        "source_chain_path": str(chain_path),
        "source_chain_sha256": sha256_file(chain_path) if chain_path.exists() else None,
        "payload": payload_built["payload"],
        "payload_hash": payload_built["payload_hash"],
        "created_at": _utc_now(),
        "tx_status": "NOT_SUBMITTED",
        "tx_hash": None,
        "notes": [
            "Local off-chain anchor event only. No blockchain submission performed.",
            "Anchor includes hashes only; no private trading data is published on-chain.",
        ],
    }
    return KeetaProofAnchorV1.model_validate(submit_anchor_placeholder(event))


def render_keeta_anchor_report(anchor: KeetaProofAnchorV1) -> str:
    return "\n".join(
        [
            "# Keeta Anchor Event Report",
            "",
            f"- Created at: `{anchor.created_at.isoformat()}`",
            f"- Network: `{anchor.network}`",
            f"- Environment: `{anchor.environment}`",
            f"- Anchor type: `{anchor.anchor_type}`",
            f"- Round ID: `{anchor.round_id}`",
            f"- Manifest hash: `{anchor.round_manifest_hash}`",
            f"- Chain latest hash: `{anchor.manifest_chain_latest_hash}`",
            f"- Chain index: `{anchor.manifest_chain_index}`",
            f"- Payload hash: `{anchor.payload_hash}`",
            f"- tx_status: `{anchor.tx_status}`",
            "",
            "- Local spec only. No blockchain write in Krok 12.",
        ]
    ) + "\n"
