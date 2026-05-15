from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.keeta_anchor import KeetaProofAnchorV1


def test_keeta_anchor_contract_validates() -> None:
    payload = {
        "schema_version": "agent_arena.keeta_anchor.v1",
        "network": "KEETA",
        "environment": "local_spec",
        "anchor_type": "ROUND_MANIFEST",
        "round_id": "round_x",
        "round_manifest_hash": "sha256:" + "a" * 64,
        "manifest_chain_latest_hash": "sha256:" + "b" * 64,
        "manifest_chain_index": 3,
        "source_manifest_path": "/tmp/m.json",
        "source_manifest_sha256": "sha256:" + "c" * 64,
        "source_chain_path": "/tmp/c.jsonl",
        "source_chain_sha256": "sha256:" + "d" * 64,
        "payload": {"x": 1},
        "payload_hash": "sha256:" + "e" * 64,
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "tx_status": "NOT_SUBMITTED",
        "tx_hash": None,
        "notes": ["local only"],
    }
    model = KeetaProofAnchorV1.model_validate(payload)
    assert model.tx_status == "NOT_SUBMITTED"

