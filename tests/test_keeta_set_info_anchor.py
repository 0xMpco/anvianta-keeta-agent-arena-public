from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import (
    build_keeta_set_info_anchor_manifest,
    build_keeta_set_info_anchor_payload,
    export_keeta_set_info_anchor_payload,
    validate_keeta_set_info_anchor_payload,
)


def _payload():
    return build_keeta_set_info_anchor_payload(
        artifact_type="PUBLIC_DASHBOARD_BUNDLE",
        artifact_hash="sha256:artifact_hash_123",
        artifact_schema_version="agent_arena.public_dashboard_bundle.v1",
        decision_intake_ledger_hash="sha256:decision_intake_hash_123",
        demo_account_execution_ledger_hash="sha256:execution_ledger_hash_123",
        performance_timeline_hash="sha256:timeline_hash_123",
        scorecard_hash="sha256:scorecard_hash_123",
        leaderboard_hash="sha256:leaderboard_hash_123",
        public_dashboard_bundle_hash="sha256:bundle_hash_123",
        generated_at=datetime(2026, 5, 8, 23, 50, 0, tzinfo=UTC),
        previous_anchor_hash="sha256:previous_anchor_hash_123",
    )


def test_payload_includes_required_anvianta_fields() -> None:
    payload = _payload()
    assert payload.project == "ANVIANTA"
    assert payload.network == "keeta_testnet_placeholder"
    assert payload.anchor_type == "SET_INFO_METADATA"
    assert payload.artifact_type == "PUBLIC_DASHBOARD_BUNDLE"


def test_payload_includes_artifact_hashes() -> None:
    payload = _payload()
    assert payload.artifact_hash.startswith("sha256:")
    assert payload.ledger_hashes.decision_intake_ledger_hash.startswith("sha256:")
    assert payload.ledger_hashes.demo_account_execution_ledger_hash.startswith("sha256:")
    assert payload.ledger_hashes.performance_timeline_hash.startswith("sha256:")
    assert payload.ledger_hashes.scorecard_hash.startswith("sha256:")
    assert payload.ledger_hashes.leaderboard_hash.startswith("sha256:")
    assert payload.ledger_hashes.public_dashboard_bundle_hash.startswith("sha256:")


def test_metadata_hash_deterministic() -> None:
    a = _payload()
    b = _payload()
    assert a.metadata_hash == b.metadata_hash


def test_validation_passes_for_valid_payload() -> None:
    payload = _payload()
    validation = validate_keeta_set_info_anchor_payload(payload=payload)
    assert validation.valid is True
    assert validation.metadata_hash_matches is True


def test_validation_fails_if_required_hash_missing_or_invalid() -> None:
    payload = _payload()
    ledger_hashes = payload.ledger_hashes.model_copy(update={"decision_intake_ledger_hash": ""})
    bad = payload.model_copy(update={"artifact_hash": "not_a_hash", "ledger_hashes": ledger_hashes})
    validation = validate_keeta_set_info_anchor_payload(payload=bad)
    assert validation.valid is False
    assert any("artifact_hash" in row for row in validation.errors)
    assert any("decision_intake_ledger_hash" in row for row in validation.errors)


def test_validation_fails_if_payload_exceeds_size_guard() -> None:
    payload = _payload()
    validation = validate_keeta_set_info_anchor_payload(payload=payload, max_payload_size_bytes=100)
    assert validation.valid is False
    assert any("payload size exceeds max size guard" in row for row in validation.errors)


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    payload = _payload()
    built = export_keeta_set_info_anchor_payload(
        payload=payload,
        payload_path=tmp_path / "keeta_set_info_anchor_payload.json",
        manifest_path=tmp_path / "keeta_set_info_anchor_manifest.json",
        generated_at=datetime(2026, 5, 8, 23, 51, 0, tzinfo=UTC),
    )
    a = build_keeta_set_info_anchor_manifest(
        payload=built.payload,
        validation=built.validation,
        payload_path=tmp_path / "keeta_set_info_anchor_payload.json",
        generated_at=datetime(2026, 5, 8, 23, 51, 0, tzinfo=UTC),
    )
    b = build_keeta_set_info_anchor_manifest(
        payload=built.payload,
        validation=built.validation,
        payload_path=tmp_path / "keeta_set_info_anchor_payload.json",
        generated_at=datetime(2026, 5, 8, 23, 51, 0, tzinfo=UTC),
    )
    assert a.manifest_hash == b.manifest_hash
