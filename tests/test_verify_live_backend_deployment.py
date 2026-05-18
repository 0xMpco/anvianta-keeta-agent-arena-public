"""Tests for KROK 256 — live backend deployment verification."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from scripts.verify_live_backend_deployment import _contains_secret, build_report


class TestNoBackendConfigured:
    def test_missing_backend_is_warn_not_pass(self):
        report = build_report(backend_url="")
        assert report["status"] == "WARN"
        assert report["status"] != "PASS"
        assert report["live_state"] in {"deployment_ready_not_live", "not_deployed"}
        assert report["backend_url_configured"] is False

    def test_missing_backend_no_endpoint_probes(self):
        report = build_report(backend_url="")
        assert report["endpoint_probes"] == []

    def test_missing_backend_explicit_not_live_note(self):
        report = build_report(backend_url="")
        joined = " ".join(report["notes"]).lower()
        assert "not a live pass" in joined or "not live" in joined


class TestSecretDetection:
    def test_detects_private_key_marker(self):
        assert _contains_secret({"private_key": "x" * 40}) is True

    def test_detects_secret_in_nested(self):
        assert _contains_secret({"data": {"api_key": "y" * 40}}) is True

    def test_clean_payload_has_no_secret(self):
        assert _contains_secret({"status": "PASS", "counts": {"commitments": 408}}) is False


class TestLiveBackendProbing:
    def test_live_pass_when_all_endpoints_ok(self):
        def fake_probe(url, timeout=8.0):
            return {"status_code": 200, "ok": True, "secret_markers_found": False}

        with patch("scripts.verify_live_backend_deployment._probe", side_effect=fake_probe):
            report = build_report(backend_url="https://example.test")
        assert report["status"] == "PASS"
        assert report["live_state"] == "live"
        assert report["backend_url_configured"] is True
        assert len(report["endpoint_probes"]) == 7

    def test_fail_when_endpoint_broken(self):
        def fake_probe(url, timeout=8.0):
            if url.endswith("/reviewer/overview"):
                return {"status_code": 500, "ok": False, "secret_markers_found": False}
            return {"status_code": 200, "ok": True, "secret_markers_found": False}

        with patch("scripts.verify_live_backend_deployment._probe", side_effect=fake_probe):
            report = build_report(backend_url="https://example.test")
        assert report["status"] == "FAIL"
        assert report["live_state"] == "configured_but_broken"

    def test_fail_when_secret_leaked(self):
        def fake_probe(url, timeout=8.0):
            return {"status_code": 200, "ok": True, "secret_markers_found": True}

        with patch("scripts.verify_live_backend_deployment._probe", side_effect=fake_probe):
            report = build_report(backend_url="https://example.test")
        assert report["status"] == "FAIL"
        assert report["live_state"] == "live_but_secret_leak"
        assert report["no_secret_leak_detected"] is False

    def test_unreachable_backend_is_fail_not_pass(self):
        def fake_probe(url, timeout=8.0):
            return {"status_code": 0, "ok": False, "secret_markers_found": False, "error": "dns failure"}

        with patch("scripts.verify_live_backend_deployment._probe", side_effect=fake_probe):
            report = build_report(backend_url="https://nonexistent.invalid")
        assert report["status"] == "FAIL"
        assert report["status"] != "PASS"
