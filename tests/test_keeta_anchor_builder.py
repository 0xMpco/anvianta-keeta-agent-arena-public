from __future__ import annotations

import json
from pathlib import Path

from agent_arena.kernel.keeta_anchor import build_keeta_anchor_event


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
CHAIN = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"
CHAIN_VALID = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"


def test_keeta_anchor_builder_deterministic_payload_hash() -> None:
    a = build_keeta_anchor_event(manifest_path=MANIFEST, chain_path=CHAIN, chain_validation_path=CHAIN_VALID)
    b = build_keeta_anchor_event(manifest_path=MANIFEST, chain_path=CHAIN, chain_validation_path=CHAIN_VALID)
    assert a.payload_hash == b.payload_hash
    assert a.tx_status == "NOT_SUBMITTED"
    assert a.source_manifest_sha256.startswith("sha256:")


def test_source_manifest_hash_included() -> None:
    anchor = build_keeta_anchor_event(manifest_path=MANIFEST, chain_path=CHAIN, chain_validation_path=CHAIN_VALID)
    assert anchor.source_manifest_sha256.startswith("sha256:")
    assert anchor.round_manifest_hash.startswith("sha256:")

