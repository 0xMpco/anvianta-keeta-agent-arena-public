"""Tests for KROK 258 — public demo rehearsal & failure simulation."""
from __future__ import annotations

import pytest

from scripts.run_public_demo_rehearsal import build_report, run_failure_simulations


class TestFailureSimulation:
    """The core guarantee: failure cases must never produce a fake PASS."""

    def test_failure_sims_never_fake_pass(self):
        result = run_failure_simulations()
        if result.get("status") == "WARN" and "skipped" in result.get("note", ""):
            pytest.skip("public repo not present")
        assert result["no_fake_pass"] is True
        assert result["status"] == "PASS"

    def test_each_simulation_is_correct(self):
        result = run_failure_simulations()
        if result.get("status") == "WARN" and "skipped" in result.get("note", ""):
            pytest.skip("public repo not present")
        sims = result["simulations"]
        for name, sim in sims.items():
            assert sim["correct"] is True, f"{name} produced wrong status: {sim}"
            assert sim["observed"] != "PASS", f"{name} faked a PASS"

    def test_missing_bundle_fails(self):
        result = run_failure_simulations()
        if result.get("status") == "WARN" and "skipped" in result.get("note", ""):
            pytest.skip("public repo not present")
        assert result["simulations"]["missing_public_bundle"]["observed"] == "FAIL"

    def test_empty_bundle_fails(self):
        result = run_failure_simulations()
        if result.get("status") == "WARN" and "skipped" in result.get("note", ""):
            pytest.skip("public repo not present")
        assert result["simulations"]["empty_bundle"]["observed"] == "FAIL"

    def test_backend_unavailable_is_warn_not_pass(self):
        result = run_failure_simulations()
        if result.get("status") == "WARN" and "skipped" in result.get("note", ""):
            pytest.skip("public repo not present")
        sim = result["simulations"]["backend_unavailable"]
        assert sim["observed"] == "WARN"
        assert sim["observed"] != "PASS"


class TestHappyPath:
    def test_report_has_both_sections(self):
        report = build_report()
        assert "happy_path" in report
        assert "failure_simulation" in report
        assert report["status"] in {"PASS", "WARN", "FAIL"}

    def test_signature_verifier_is_warn_not_pass(self):
        """Unsigned demo bundle → signature verifier WARN, never PASS."""
        report = build_report()
        sig = report["happy_path"]["checks"]["signature_verifier"]
        assert sig["status"] in {"WARN", "NOT_PUBLISHED"}
        assert sig["status"] != "PASS"

    def test_overall_status_not_fail(self):
        report = build_report()
        # Happy path may WARN (signature unsigned, frontend not live) but the
        # failure simulation must pass, so overall must not be FAIL.
        assert report["status"] != "FAIL"
