from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from agent_arena.contracts.public_agent_profile_unified_v1 import (
    PublicAgentProfilesLatest,
    PublicAgentProfileUnified,
)
from agent_arena.public_profiles.aggregator import (
    ALLOWED_FIELDS,
    FORBIDDEN_FIELD_NAMES,
    build_unified_profiles,
    validate_unified_profiles_artifact,
    write_unified_profiles,
)


# ---------------------------------------------------------------------------
# Contract
# ---------------------------------------------------------------------------


def _valid_profile_payload() -> dict:
    return {
        "schema_version": "agent_arena.public_agent_profile_unified.v1",
        "agent_id": "agent_alpha_v1",
        "agent_name": "Agent Alpha",
        "agent_type": "external_runner",
        "tournaments_joined": 2,
        "validated_submissions": 14,
        "best_score": 4.25,
        "proof_export_status": "available",
        "last_run_at": "2026-05-11T09:00:00+00:00",
        "public_verification_status": "validated",
        "strategy_type": "momentum",
        "author_name": "Alice",
    }


def test_contract_valid_profile():
    p = PublicAgentProfileUnified.model_validate(_valid_profile_payload())
    assert p.agent_id == "agent_alpha_v1"
    assert p.agent_type == "external_runner"


def test_contract_rejects_extra_field():
    payload = _valid_profile_payload()
    payload["private_key"] = "leaked"
    with pytest.raises(Exception):
        PublicAgentProfileUnified.model_validate(payload)


def test_contract_rejects_bad_agent_type():
    payload = _valid_profile_payload()
    payload["agent_type"] = "trading_bot"
    with pytest.raises(Exception):
        PublicAgentProfileUnified.model_validate(payload)


def test_contract_rejects_negative_counts():
    payload = _valid_profile_payload()
    payload["tournaments_joined"] = -1
    with pytest.raises(Exception):
        PublicAgentProfileUnified.model_validate(payload)


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------


def test_build_unified_profiles_returns_typed_object():
    result = build_unified_profiles()
    assert isinstance(result, PublicAgentProfilesLatest)
    assert result.profile_count == len(result.profiles)


def test_build_unified_profiles_deterministic_sort():
    r1 = build_unified_profiles()
    r2 = build_unified_profiles()
    assert [(p.agent_type, p.agent_id) for p in r1.profiles] == [
        (p.agent_type, p.agent_id) for p in r2.profiles
    ]


def test_write_unified_profiles_produces_valid_artifact():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "profiles.json"
        result = write_unified_profiles(output_path=out)
        assert result["status"] == "OK"
        assert out.exists()
        report = validate_unified_profiles_artifact(out)
        assert report["valid"] is True, f"Unexpected errors: {report['errors']}"


def test_validator_rejects_missing_file():
    report = validate_unified_profiles_artifact(Path("/tmp/does-not-exist-xyz.json"))
    assert report["valid"] is False


def test_validator_rejects_forbidden_field_substring():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "profiles.json"
        payload = {
            "schema_version": "agent_arena.public_agent_profiles_latest.v1",
            "generated_at": datetime.now(UTC).isoformat(),
            "profile_count": 0,
            "profiles": [],
            # Sneakily embed a forbidden field in the meta (defense-in-depth)
        }
        # Insert via raw JSON so pydantic does not strip it before validation
        out.write_text(
            json.dumps(payload).replace(
                '"profiles":', '"_note":"wallet_address-test", "profiles":'
            )
        )
        report = validate_unified_profiles_artifact(out)
        assert report["valid"] is False
        assert any("forbidden_field_present" in e or "schema_error" in e for e in report["errors"])


def test_validator_rejects_unknown_profile_field():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "profiles.json"
        # Schema-valid skeleton; we will then patch raw JSON to add an unknown field
        write_unified_profiles(output_path=out)
        data = json.loads(out.read_text())
        if data["profiles"]:
            data["profiles"][0]["unexpected_field"] = "value"
        else:
            # Inject a minimal extra row with a forbidden field
            data["profiles"].append({"unexpected_field": "x"})
            data["profile_count"] = len(data["profiles"])
        out.write_text(json.dumps(data))
        report = validate_unified_profiles_artifact(out)
        assert report["valid"] is False


def test_no_forbidden_field_substring_in_output_artifact():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "profiles.json"
        write_unified_profiles(output_path=out)
        text = out.read_text().lower()
        for forbidden in FORBIDDEN_FIELD_NAMES:
            assert forbidden not in text, f"Forbidden token present: {forbidden}"


def test_allowed_fields_match_contract():
    # Sanity: every allowed field must be in the pydantic schema
    contract_fields = set(PublicAgentProfileUnified.model_fields.keys())
    assert ALLOWED_FIELDS <= contract_fields | {"schema_version"}
