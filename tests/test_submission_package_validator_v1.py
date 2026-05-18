from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from agent_arena.submission_package.validator import validate_submission_package


EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "external_agents" / "submission_package_v1"
EXAMPLE_MANIFEST = EXAMPLE_DIR / "agent_manifest.example.json"
EXAMPLE_SUBMISSION = EXAMPLE_DIR / "submission.example.json"


def _write(d: Path, name: str, payload: dict | str) -> Path:
    p = d / name
    if isinstance(payload, str):
        p.write_text(payload)
    else:
        p.write_text(json.dumps(payload))
    return p


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


def test_example_package_is_valid():
    result = validate_submission_package(EXAMPLE_MANIFEST, EXAMPLE_SUBMISSION)
    assert result.valid is True, f"Expected valid, got errors: {result.errors}"
    assert result.agent_id == "example_submission_package_agent_v1"
    assert result.tournament_id == "ext_runner_tournament_001"
    assert result.context_id.startswith("ctx_")


# ---------------------------------------------------------------------------
# Manifest rejection cases
# ---------------------------------------------------------------------------


def _valid_manifest() -> dict:
    return json.loads(EXAMPLE_MANIFEST.read_text())


def _valid_submission() -> dict:
    return json.loads(EXAMPLE_SUBMISSION.read_text())


def test_missing_manifest_file():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        sub_path = _write(d, "sub.json", _valid_submission())
        result = validate_submission_package(d / "missing.json", sub_path)
        assert result.valid is False
        assert any("manifest:file_not_found" in e for e in result.errors)


def test_malformed_manifest_json():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        m_path = _write(d, "manifest.json", "{ not valid")
        s_path = _write(d, "sub.json", _valid_submission())
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False
        assert any("malformed_json" in e for e in result.errors)


def test_manifest_missing_required_field():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        m = _valid_manifest()
        del m["agent_id"]
        m_path = _write(d, "manifest.json", m)
        s_path = _write(d, "sub.json", _valid_submission())
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False
        assert any("manifest:" in e and "agent_id" in e for e in result.errors)


def test_manifest_extra_field_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        m = _valid_manifest()
        m["secret_field"] = "leaked"
        m_path = _write(d, "manifest.json", m)
        s_path = _write(d, "sub.json", _valid_submission())
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


def test_manifest_agent_id_too_short():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        m = _valid_manifest()
        m["agent_id"] = "ab"
        s = _valid_submission()
        s["agent_id"] = "ab"
        m_path = _write(d, "manifest.json", m)
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


# ---------------------------------------------------------------------------
# Submission rejection cases
# ---------------------------------------------------------------------------


def test_submission_invalid_action():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = _valid_submission()
        s["action"] = "BUY"
        m_path = _write(d, "manifest.json", _valid_manifest())
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


def test_submission_confidence_out_of_range():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = _valid_submission()
        s["confidence"] = 1.5
        m_path = _write(d, "manifest.json", _valid_manifest())
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


def test_submission_missing_tournament_id():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = _valid_submission()
        del s["tournament_id"]
        m_path = _write(d, "manifest.json", _valid_manifest())
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


def test_submission_extra_field_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = _valid_submission()
        s["execute_trade"] = True
        m_path = _write(d, "manifest.json", _valid_manifest())
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


def test_submission_bad_timestamp():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = _valid_submission()
        s["generated_at"] = "not-a-real-date"
        m_path = _write(d, "manifest.json", _valid_manifest())
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False


# ---------------------------------------------------------------------------
# Cross-field
# ---------------------------------------------------------------------------


def test_agent_id_mismatch_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        m = _valid_manifest()
        s = _valid_submission()
        s["agent_id"] = "different_agent_id_v1"
        m_path = _write(d, "manifest.json", m)
        s_path = _write(d, "sub.json", s)
        result = validate_submission_package(m_path, s_path)
        assert result.valid is False
        assert any("agent_id_mismatch" in e for e in result.errors)


# ---------------------------------------------------------------------------
# Output structure
# ---------------------------------------------------------------------------


def test_result_serializable_to_json():
    result = validate_submission_package(EXAMPLE_MANIFEST, EXAMPLE_SUBMISSION)
    payload = result.model_dump(mode="json")
    assert payload["schema_version"] == "agent_arena.submission_package_validation_result.v1"
    json.dumps(payload)  # must serialize without error
