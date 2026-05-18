from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_account_info_fixture import (
    build_keeta_set_info_account_info_fixture,
    build_keeta_set_info_account_info_fixture_manifest,
    export_keeta_set_info_account_info_fixture,
    validate_keeta_set_info_account_info_fixture,
)
from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload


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


def test_fixture_includes_name_description_and_metadata_candidates() -> None:
    fixture = build_keeta_set_info_account_info_fixture(payload=_payload())
    assert len(fixture.candidates) >= 1
    for candidate in fixture.candidates:
        payload = candidate.info_payload
        assert "name" in payload
        assert "description" in payload
        assert "metadata" in payload


def test_fixture_includes_metadata_string_candidate() -> None:
    fixture = build_keeta_set_info_account_info_fixture(payload=_payload())
    types = {candidate.candidate_type for candidate in fixture.candidates}
    assert "METADATA_STRING" in types


def test_fixture_records_unknowns_honestly() -> None:
    fixture = build_keeta_set_info_account_info_fixture(payload=_payload())
    assert isinstance(fixture.unknowns, list)
    assert len(fixture.unknowns) >= 1


def test_validation_does_not_claim_full_ready_without_typecheck_evidence() -> None:
    fixture = build_keeta_set_info_account_info_fixture(payload=_payload())
    validation = validate_keeta_set_info_account_info_fixture(fixture=fixture)
    if validation.status == "FIXTURE_READY":
        assert validation.local_typescript_typecheck_performed is True


def test_fixture_hash_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 25, 0, tzinfo=UTC)
    a = build_keeta_set_info_account_info_fixture(payload=_payload(), generated_at=ts)
    b = build_keeta_set_info_account_info_fixture(payload=_payload(), generated_at=ts)
    assert a.fixture_hash == b.fixture_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    ts = datetime(2026, 5, 9, 0, 26, 0, tzinfo=UTC)
    fixture = build_keeta_set_info_account_info_fixture(payload=_payload(), generated_at=ts)
    validation = validate_keeta_set_info_account_info_fixture(fixture=fixture)
    a = build_keeta_set_info_account_info_fixture_manifest(
        fixture=fixture,
        validation=validation,
        fixture_path=tmp_path / "keeta_set_info_account_info_fixture.json",
        generated_at=ts,
    )
    b = build_keeta_set_info_account_info_fixture_manifest(
        fixture=fixture,
        validation=validation,
        fixture_path=tmp_path / "keeta_set_info_account_info_fixture.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_no_secrets_or_private_keys_in_exported_fixture(tmp_path: Path) -> None:
    fixture = build_keeta_set_info_account_info_fixture(payload=_payload())
    built = export_keeta_set_info_account_info_fixture(
        fixture=fixture,
        fixture_path=tmp_path / "keeta_set_info_account_info_fixture.json",
        manifest_path=tmp_path / "keeta_set_info_account_info_fixture_manifest.json",
    )
    serialized = json.dumps(
        {
            "fixture": built.fixture.model_dump(mode="json"),
            "manifest": built.manifest.model_dump(mode="json"),
        }
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert "sensitive_seed_value" not in serialized
    assert '"private_key":' not in serialized
