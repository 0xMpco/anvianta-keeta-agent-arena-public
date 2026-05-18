from __future__ import annotations

from unittest.mock import patch

from scripts.run_live_tournament_smoke_test import run_live_tournament_smoke_test


def test_smoke_warn_with_unsigned_and_verifier_warn() -> None:
    with (
        patch(
            "scripts.run_live_tournament_smoke_test.run_openclaw_connection_spike",
            return_value={
                "status": "PASS",
                "context": {"context_id": "ctx1"},
                "decision": {"action": "HOLD", "signed": False},
                "failures": [],
            },
        ),
        patch(
            "scripts.run_live_tournament_smoke_test.run_external_verifier_reproduction_kit",
            return_value={
                "status": "WARN",
                "verifier_parity": {"status": "PASS"},
                "python_verifier": {"status": "PASS"},
                "typescript_verifier": {"status": "PASS"},
                "signature_layer": {"status": "WARN"},
            },
        ),
    ):
        payload = run_live_tournament_smoke_test()

    assert payload["status"] == "WARN"
    assert payload["mode"] == "paper_demo_only"
    assert payload["failure_capture"]["missing_signatures"] == 1
