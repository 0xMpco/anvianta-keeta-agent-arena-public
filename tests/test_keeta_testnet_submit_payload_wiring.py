from __future__ import annotations

import json
import socket
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_testnet_submit_payload_wiring import (
    build_keeta_testnet_submit_payload_wiring,
    build_keeta_testnet_submit_payload_wiring_manifest,
    export_keeta_testnet_submit_payload_wiring,
    validate_keeta_testnet_submit_payload_wiring,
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


def test_wiring_selects_only_conservative_candidate_types() -> None:
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    assert wiring.selected_candidate_type in {"METADATA_STRING", "MINIMAL_REQUIRED_FIELDS", None}
    assert "METADATA_OBJECT" in wiring.rejected_candidate_types


def test_wiring_requires_local_typecheck_performed() -> None:
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    if wiring.status.status == "WIRED_DRY_RUN_READY":
        assert wiring.status.fixture_typecheck_performed is True


def test_wiring_blocks_when_local_typecheck_missing(monkeypatch) -> None:
    import agent_arena.proof.keeta_set_info_account_info_fixture as fixture_mod

    monkeypatch.setattr(
        fixture_mod,
        "_run_local_typescript_fixture_check",
        lambda candidates: (False, None, "forced-missing-ts-evidence"),
    )
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    assert wiring.status.status in {"BLOCKED_UNSAFE_FIXTURE", "BLOCKED_NO_VALID_FIXTURE", "PLACEHOLDER_ONLY"}
    assert wiring.status.fixture_typecheck_performed is False


def test_wiring_produces_set_info_argument_preview() -> None:
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    preview = wiring.submit_argument_preview
    assert preview["method"] == "UserClient.setInfo"
    assert isinstance(preview["info_arg"], dict)


def test_wiring_rejects_metadata_object_selection() -> None:
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    if wiring.selected_candidate_type is not None:
        assert wiring.selected_candidate_type != "METADATA_OBJECT"


def test_no_secrets_private_keys_in_artifact(tmp_path: Path) -> None:
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    built = export_keeta_testnet_submit_payload_wiring(
        wiring=wiring,
        wiring_path=tmp_path / "keeta_testnet_submit_payload_wiring.json",
        manifest_path=tmp_path / "keeta_testnet_submit_payload_wiring_manifest.json",
    )
    serialized = json.dumps(
        {
            "wiring": built.wiring.model_dump(mode="json"),
            "manifest": built.manifest.model_dump(mode="json"),
        }
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert "sensitive_seed_value" not in serialized
    assert '"private_key":' not in serialized


def test_wiring_hash_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 40, 0, tzinfo=UTC)
    a = build_keeta_testnet_submit_payload_wiring(payload=_payload(), generated_at=ts)
    b = build_keeta_testnet_submit_payload_wiring(payload=_payload(), generated_at=ts)
    assert a.wiring_hash == b.wiring_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    ts = datetime(2026, 5, 9, 0, 41, 0, tzinfo=UTC)
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload(), generated_at=ts)
    validation = validate_keeta_testnet_submit_payload_wiring(wiring=wiring)
    a = build_keeta_testnet_submit_payload_wiring_manifest(
        wiring=wiring,
        validation=validation,
        wiring_path=tmp_path / "keeta_testnet_submit_payload_wiring.json",
        generated_at=ts,
    )
    b = build_keeta_testnet_submit_payload_wiring_manifest(
        wiring=wiring,
        validation=validation,
        wiring_path=tmp_path / "keeta_testnet_submit_payload_wiring.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_wiring_build_does_not_perform_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    wiring = build_keeta_testnet_submit_payload_wiring(payload=_payload())
    assert wiring.no_network_call_performed is True
