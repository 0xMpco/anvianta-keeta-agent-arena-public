from __future__ import annotations

import json
from pathlib import Path

from scripts.build_keeta_public_verifier_report import build_report, render_markdown

ROOT = Path(__file__).resolve().parents[1]

PASS_RECEIPT = {
    "schema_version": "anvianta.keeta_anchor_receipt.v1",
    "project": "ANVIANTA",
    "verification_result": "PASS",
    "confidence": "sdk_state_payload_hash_confirmed",
    "payload_hash": "sha256:" + "a" * 64,
    "set_info_block_hash": "4C4163F1E696E0AA0CECCA59766E54E42BF5EBECB6017899CFC6F76229A78B04",
    "explorer_confirmed": False,
    "sdk_methods_used": ["Client.getAccountInfo", "Client.getChain"],
    "source_payload_path": "/tmp/anchor_payload_latest.json",
}


def _write(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_report_generated_from_pass_receipt(tmp_path: Path) -> None:
    receipt = _write(tmp_path / "anchor_receipt_latest.json", PASS_RECEIPT)
    manifest = _write(
        tmp_path / "evidence_pack_manifest.json",
        {
            "included_files": [
                {
                    "source_relative_path": "runtime/keeta/anchor_receipts/anchor_receipt_latest.json"
                }
            ],
            "keeta_anchor_evidence": {"qualifies_as_positive_evidence": True},
        },
    )
    report = build_report(receipt_path=receipt, evidence_pack_manifest=manifest)
    assert report["verification_result"] == "PASS"
    assert report["confidence"] == "sdk_state_payload_hash_confirmed"
    assert report["payload_hash"] == PASS_RECEIPT["payload_hash"]
    assert report["set_info_block_hash"] == PASS_RECEIPT["set_info_block_hash"]


def test_report_marks_fail_receipt_non_positive(tmp_path: Path) -> None:
    bad = dict(PASS_RECEIPT)
    bad["verification_result"] = "FAIL"
    bad["confidence"] = "sdk_state_verification_failed"
    receipt = _write(tmp_path / "anchor_receipt_latest.json", bad)
    manifest = _write(
        tmp_path / "evidence_pack_manifest.json",
        {
            "included_files": [],
            "keeta_anchor_evidence": {"qualifies_as_positive_evidence": False},
        },
    )
    report = build_report(receipt_path=receipt, evidence_pack_manifest=manifest)
    assert report["verification_result"] == "FAIL"
    assert report["evidence_pack_inclusion"]["receipt_qualifies_as_positive_evidence"] is False


def test_report_explorer_confirmed_stays_false(tmp_path: Path) -> None:
    spoof = dict(PASS_RECEIPT)
    spoof["explorer_confirmed"] = True
    receipt = _write(tmp_path / "anchor_receipt_latest.json", spoof)
    report = build_report(
        receipt_path=receipt,
        evidence_pack_manifest=tmp_path / "missing_manifest.json",
    )
    assert report["explorer_confirmed"] is False
    md = render_markdown(report).lower()
    assert "explorer_confirmed: `false`" in md


def test_report_forbidden_claims_absent_from_markdown(tmp_path: Path) -> None:
    receipt = _write(tmp_path / "anchor_receipt_latest.json", PASS_RECEIPT)
    report = build_report(
        receipt_path=receipt,
        evidence_pack_manifest=tmp_path / "missing_manifest.json",
    )
    md = render_markdown(report).lower()
    assert "mainnet-ready" not in md
    assert "trustless blockchain proof" not in md
    assert "explorer-confirmed" not in md


def test_keeta_verifier_wrapper_exists() -> None:
    wrapper = ROOT / "bin" / "agent-arena-verify-keeta-anchor-receipt"
    assert wrapper.exists()
    assert wrapper.is_file()
