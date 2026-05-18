"""Tests for KROK 254 — TypeScript signature verifier (Python wrapper)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from scripts.build_signature_second_verifier import run_ts_signature_verifier


# ---------------------------------------------------------------------------
# Helper to make a fake subprocess result
# ---------------------------------------------------------------------------

def _make_proc(returncode: int, stdout: str, stderr: str = "") -> MagicMock:
    m = MagicMock()
    m.returncode = returncode
    m.stdout = stdout
    m.stderr = stderr
    return m


WARN_OUTPUT = json.dumps({
    "schema_version": "agent_arena.signature_second_verifier.v1",
    "status": "WARN",
    "signatures_checked": 0,
    "signatures_valid": 0,
    "signatures_invalid": 0,
    "unsigned_legacy_demo_count": 408,
    "public_keys_checked": 10,
    "failures": [],
    "warnings": ["All 408 records are legacy unsigned demo records. Independent authorship verification is NOT possible for this bundle."],
    "limitations": ["Demo bundle contains legacy unsigned records."],
})

PASS_OUTPUT = json.dumps({
    "schema_version": "agent_arena.signature_second_verifier.v1",
    "status": "PASS",
    "signatures_checked": 5,
    "signatures_valid": 5,
    "signatures_invalid": 0,
    "unsigned_legacy_demo_count": 0,
    "public_keys_checked": 2,
    "failures": [],
    "warnings": [],
    "limitations": [],
})

FAIL_OUTPUT = json.dumps({
    "schema_version": "agent_arena.signature_second_verifier.v1",
    "status": "FAIL",
    "signatures_checked": 3,
    "signatures_valid": 2,
    "signatures_invalid": 1,
    "unsigned_legacy_demo_count": 0,
    "public_keys_checked": 2,
    "failures": [{"reason": "signature_invalid", "commitment_id": "x"}],
    "warnings": [],
    "limitations": [],
})


class TestSignatureVerifierStatuses:
    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_warn_on_unsigned_bundle(self, mock_run):
        mock_run.return_value = _make_proc(0, WARN_OUTPUT)
        result = run_ts_signature_verifier()
        assert result["status"] == "WARN"
        assert result["unsigned_legacy_demo_count"] == 408
        assert result["signatures_checked"] == 0
        assert any("NOT possible" in w for w in result["warnings"])

    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_pass_on_valid_signatures(self, mock_run):
        mock_run.return_value = _make_proc(0, PASS_OUTPUT)
        result = run_ts_signature_verifier()
        assert result["status"] == "PASS"
        assert result["signatures_valid"] == 5
        assert result["signatures_invalid"] == 0

    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_fail_on_invalid_signatures(self, mock_run):
        mock_run.return_value = _make_proc(1, FAIL_OUTPUT)
        result = run_ts_signature_verifier()
        assert result["status"] == "FAIL"
        assert result["signatures_invalid"] == 1
        assert len(result["failures"]) == 1

    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_fail_on_execution_error(self, mock_run):
        mock_run.return_value = _make_proc(2, "", "Fatal error")
        result = run_ts_signature_verifier()
        assert result["status"] == "FAIL"
        failures = result.get("failures", [])
        assert any(f.get("reason") == "ts_verifier_execution_failed" for f in failures)

    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_fail_on_no_output(self, mock_run):
        mock_run.return_value = _make_proc(0, "")
        result = run_ts_signature_verifier()
        assert result["status"] == "FAIL"
        failures = result.get("failures", [])
        assert any(f.get("reason") == "ts_verifier_no_output" for f in failures)

    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_warn_is_not_pass(self, mock_run):
        """WARN must not be treated as PASS — they are distinct statuses."""
        mock_run.return_value = _make_proc(0, WARN_OUTPUT)
        result = run_ts_signature_verifier()
        assert result["status"] != "PASS"

    @patch("scripts.build_signature_second_verifier.subprocess.run")
    def test_output_file_written(self, mock_run, tmp_path):
        mock_run.return_value = _make_proc(0, WARN_OUTPUT)
        import scripts.build_signature_second_verifier as m
        orig = m.OUTPUT
        m.OUTPUT = tmp_path / "signature_second_verifier_latest.json"
        try:
            m.main()
            assert (tmp_path / "signature_second_verifier_latest.json").exists()
        finally:
            m.OUTPUT = orig


class TestRealBundle:
    """Integration test against the actual public verifier bundle."""

    def test_real_bundle_is_warn(self):
        """Real demo bundle has no signatures → must be WARN, not PASS."""
        real_bundle = (
            Path(__file__).resolve().parents[1]
            / "artifacts"
            / "public_verifier_bundle"
        )
        if not real_bundle.exists():
            pytest.skip("public_verifier_bundle not present")

        result = run_ts_signature_verifier(bundle_dir=real_bundle)
        # Must be WARN (unsigned demo) — never PASS on absence of signatures
        assert result["status"] in {"WARN", "NOT_APPLICABLE"}, (
            f"Expected WARN or NOT_APPLICABLE for unsigned bundle, got {result['status']}"
        )
        assert result["signatures_checked"] == 0
