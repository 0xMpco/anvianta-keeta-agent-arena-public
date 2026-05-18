from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from scripts.run_external_verifier_reproduction_kit import run_external_verifier_reproduction_kit


def test_warn_when_optional_keeta_missing(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    evidence = tmp_path / "evidence"
    evidence.mkdir()

    with (
        patch("scripts.run_external_verifier_reproduction_kit.verify_bundle_py", return_value={"status": "PASS", "checked_counts": {"commitments": 1, "reveals": 1, "audits": 1}}),
        patch("scripts.run_external_verifier_reproduction_kit._run_ts_bundle_verifier", return_value={"status": "PASS", "checked_counts": {"commitments": 1, "reveals": 1, "audits": 1}}),
        patch("scripts.run_external_verifier_reproduction_kit.run_ts_signature_verifier", return_value={"status": "WARN"}),
        patch("scripts.run_external_verifier_reproduction_kit.verify_evidence_pack", return_value={"status": "PASS"}),
    ):
        payload = run_external_verifier_reproduction_kit(
            bundle_dir=bundle,
            evidence_pack_dir=evidence,
            keeta_receipt_path=tmp_path / "missing.json",
            verify_keeta=True,
            include_public_export_integrity=False,
        )

    assert payload["status"] == "WARN"
    assert payload["keeta_receipt_check"]["status"] == "WARN"


def test_fail_when_verifier_mismatch(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    evidence = tmp_path / "evidence"
    evidence.mkdir()

    with (
        patch("scripts.run_external_verifier_reproduction_kit.verify_bundle_py", return_value={"status": "PASS", "checked_counts": {"commitments": 2, "reveals": 2, "audits": 2}}),
        patch("scripts.run_external_verifier_reproduction_kit._run_ts_bundle_verifier", return_value={"status": "PASS", "checked_counts": {"commitments": 1, "reveals": 1, "audits": 1}}),
        patch("scripts.run_external_verifier_reproduction_kit.run_ts_signature_verifier", return_value={"status": "PASS"}),
        patch("scripts.run_external_verifier_reproduction_kit.verify_evidence_pack", return_value={"status": "PASS"}),
    ):
        payload = run_external_verifier_reproduction_kit(
            bundle_dir=bundle,
            evidence_pack_dir=evidence,
            keeta_receipt_path=None,
            verify_keeta=False,
            include_public_export_integrity=False,
        )

    assert payload["verifier_parity"]["status"] == "FAIL"
    assert payload["status"] == "FAIL"
