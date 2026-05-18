"""KROK 226 — Keeta receipt evidence + public claim policy closure tests."""

from __future__ import annotations

import json
from pathlib import Path

from agent_arena.proof.keeta_public_claim_policy import (
    ALLOWED_CLAIMS,
    FORBIDDEN_CLAIMS,
    build_public_claim_policy,
)
from agent_arena.proof.keeta_receipt_evidence import (
    KEETA_RECEIPT_LIMITATIONS,
    summarize_keeta_receipt,
)

ROOT = Path(__file__).resolve().parents[1]

PASS_RECEIPT = {
    "schema_version": "anvianta.keeta_anchor_receipt.v1",
    "project": "ANVIANTA",
    "verification_result": "PASS",
    "confidence": "sdk_state_payload_hash_confirmed",
    "payload_hash": "sha256:" + "c" * 64,
    "set_info_block_hash": "4C4163F1E696E0AA0CECCA59766E54E42BF5EBECB6017899CFC6F76229A78B04",
    "explorer_confirmed": False,
}


def _write(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_pass_receipt_qualifies_as_positive_evidence(tmp_path: Path) -> None:
    rp = _write(tmp_path / "anchor_receipt_latest.json", PASS_RECEIPT)
    summary = summarize_keeta_receipt(rp)
    assert summary["present"] is True
    assert summary["qualifies_as_positive_evidence"] is True
    assert summary["verification_result"] == "PASS"
    assert summary["confidence"] == "sdk_state_payload_hash_confirmed"
    assert summary["set_info_block_hash"] == PASS_RECEIPT["set_info_block_hash"]


def test_fail_receipt_not_counted_as_positive_evidence(tmp_path: Path) -> None:
    bad = dict(PASS_RECEIPT)
    bad["verification_result"] = "FAIL"
    bad["confidence"] = "sdk_state_verification_failed"
    rp = _write(tmp_path / "anchor_receipt_latest.json", bad)
    summary = summarize_keeta_receipt(rp)
    assert summary["present"] is True
    assert summary["qualifies_as_positive_evidence"] is False
    assert any("verification_result" in r for r in summary["reasons"])


def test_warn_receipt_not_counted_as_positive_evidence(tmp_path: Path) -> None:
    warn = dict(PASS_RECEIPT)
    warn["verification_result"] = "WARN"
    warn["confidence"] = "sdk_state_metadata_confirmed_block_missing"
    warn["set_info_block_hash"] = None
    rp = _write(tmp_path / "anchor_receipt_latest.json", warn)
    summary = summarize_keeta_receipt(rp)
    assert summary["qualifies_as_positive_evidence"] is False


def test_explorer_confirmed_true_is_rejected(tmp_path: Path) -> None:
    spoof = dict(PASS_RECEIPT)
    spoof["explorer_confirmed"] = True
    rp = _write(tmp_path / "anchor_receipt_latest.json", spoof)
    summary = summarize_keeta_receipt(rp)
    assert summary["qualifies_as_positive_evidence"] is False
    assert any("explorer_confirmed" in r for r in summary["reasons"])


def test_missing_receipt_is_optional_not_error(tmp_path: Path) -> None:
    summary = summarize_keeta_receipt(tmp_path / "does_not_exist.json")
    assert summary["present"] is False
    assert summary["qualifies_as_positive_evidence"] is False


def test_receipt_limitations_preserved(tmp_path: Path) -> None:
    rp = _write(tmp_path / "anchor_receipt_latest.json", PASS_RECEIPT)
    summary = summarize_keeta_receipt(rp)
    assert summary["limitations"] == KEETA_RECEIPT_LIMITATIONS
    assert any("testnet only" in lim.lower() for lim in summary["limitations"])
    assert any("not an immutable" in lim.lower() for lim in summary["limitations"])


def test_public_claim_policy_allowed_and_forbidden_examples(tmp_path: Path) -> None:
    rp = _write(tmp_path / "anchor_receipt_latest.json", PASS_RECEIPT)
    policy = build_public_claim_policy(receipt_path=rp)
    assert policy["receipt_qualifies_as_positive_evidence"] is True
    assert (
        "ANVIANTA has SDK-state payload-hash confirmation on Keeta testnet "
        "for its proof-bundle anchor payload." in policy["allowed_claims"]
    )
    assert "explorer-confirmed" in policy["forbidden_claims"]
    assert "mainnet-ready" in policy["forbidden_claims"]
    assert "production settlement" in policy["forbidden_claims"]
    # Approved statement must not positively assert forbidden wording.
    stmt = policy["approved_public_statement"].lower()
    assert "mainnet" not in stmt
    assert "immutable" not in stmt
    assert "trustless" not in stmt
    assert "production settlement" not in stmt


def test_public_claim_policy_downgrades_without_qualifying_receipt(tmp_path: Path) -> None:
    bad = dict(PASS_RECEIPT)
    bad["verification_result"] = "FAIL"
    rp = _write(tmp_path / "anchor_receipt_latest.json", bad)
    policy = build_public_claim_policy(receipt_path=rp)
    assert policy["receipt_qualifies_as_positive_evidence"] is False
    assert "makes no SDK-state payload-hash confirmation claim" in (
        policy["approved_public_statement"]
    )


def test_allowed_and_forbidden_lists_are_nonempty_and_disjoint() -> None:
    assert ALLOWED_CLAIMS and FORBIDDEN_CLAIMS
    for forbidden in FORBIDDEN_CLAIMS:
        for allowed in ALLOWED_CLAIMS:
            assert forbidden not in allowed


def test_live_receipt_currently_qualifies_and_release_artifacts_present() -> None:
    """Integration: the live KROK 224/225 receipt is PASS and wired in."""
    live = ROOT / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"
    summary = summarize_keeta_receipt(live)
    assert summary["present"] is True
    assert summary["qualifies_as_positive_evidence"] is True
    assert summary["verification_result"] == "PASS"
    assert summary["confidence"] == "sdk_state_payload_hash_confirmed"
    assert summary["explorer_confirmed"] is False

    mirror = json.loads(
        (ROOT / "runtime" / "trust" / "public_root_hash_mirror_latest.json").read_text(
            encoding="utf-8"
        )
    )
    assert mirror["keeta_anchor_evidence"]["qualifies_as_positive_evidence"] is True

    pack = json.loads(
        (
            ROOT / "runtime" / "evidence_packs" / "latest" / "evidence_pack_manifest.json"
        ).read_text(encoding="utf-8")
    )
    assert pack["keeta_anchor_evidence"]["qualifies_as_positive_evidence"] is True
