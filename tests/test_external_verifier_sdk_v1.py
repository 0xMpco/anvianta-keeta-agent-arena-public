from __future__ import annotations

import json
from pathlib import Path

from agent_arena.external_verifier_sdk import (
    cleanup_temp_bundle_registries,
    load_public_keys_from_bundle,
    summarize_verification_result,
    verify_provenance_graph,
    verify_public_bundle,
    verify_signed_decision,
)
from tests.test_public_verifier_bundle import _seed_bundle_source
from agent_arena.proof.public_verifier_bundle import build_public_verifier_bundle, write_public_verifier_bundle


def _make_bundle(tmp_path: Path) -> Path:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    return write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)


def test_sdk_verifies_valid_bundle(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    result = verify_public_bundle(bundle)
    assert result["status"] == "PASS"


def test_sdk_fails_tampered_bundle(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    rows = [json.loads(line) for line in (bundle / "commitments.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rows[0]["commitment_hash"] = "sha256:" + "1" * 64
    (bundle / "commitments.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    result = verify_public_bundle(bundle)
    assert result["status"] == "FAIL"


def test_sdk_verifies_signed_decision_with_bundle_key(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    reveals = [json.loads(line) for line in (bundle / "reveals.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    payload = reveals[0]["decision_payload"]
    registry = load_public_keys_from_bundle(bundle)
    result = verify_signed_decision(decision_payload=payload, registry=registry)
    assert result["status"] == "PASS"


def test_sdk_reports_limitations_and_provenance_validation(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    result = summarize_verification_result(verify_public_bundle(bundle))
    assert "limitations" in result
    prov_path = tmp_path / "provenance.json"
    prov_path.write_text(
        json.dumps(
                {
                    "schema_version": "agent_arena.artifact_provenance_graph.v1",
                    "graph_id": "graph_0001",
                    "generated_at": "2026-05-14T00:00:00Z",
                    "graph_hash": "sha256:" + "2" * 64,
                "root_artifact_id": "public_verifier_bundle",
                "references": [],
                "edges": [],
                "warnings": ["operator-trusted holdout metadata"],
                "limitations": ["local-only verification context"],
            }
        ),
        encoding="utf-8",
    )
    p = verify_provenance_graph(prov_path)
    assert p["status"] == "PASS"


def test_sdk_importable_without_api_bootstrap() -> None:
    import agent_arena.external_verifier_sdk as sdk

    assert hasattr(sdk, "verify_public_bundle")


def test_sdk_temp_registry_cleanup(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    registry = load_public_keys_from_bundle(bundle)
    path = registry.path
    assert path.exists()
    cleanup_temp_bundle_registries()
    assert not path.exists()
