from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.proof.keeta_receipt_evidence import summarize_keeta_receipt

ROOT = Path(__file__).resolve().parents[2]

PUBLIC_REVIEWER_HUB_URL = "https://0xmpco.github.io/anvianta-keeta-agent-arena-public/"
PUBLIC_REVIEWER_REPO_URL = "https://github.com/0xMpco/anvianta-keeta-agent-arena-public"

RELEASE_SUMMARY_PATH = ROOT / "runtime" / "trust" / "release_profile_trust_gate_summary_latest.json"
EVIDENCE_PACK_PATH = ROOT / "runtime" / "evidence_packs" / "latest" / "evidence_pack_manifest.json"
KEETA_RECEIPT_PATH = ROOT / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"
KEETA_REPORT_PATH = ROOT / "runtime" / "keeta" / "keeta_public_verifier_report_latest.json"
LEADERBOARD_CONFIDENCE_PATH = ROOT / "runtime" / "dashboard" / "leaderboard_split_latest.json"
SUBMISSION_READINESS_PATH = ROOT / "runtime" / "submission" / "hackathon_submission_readiness_pack_latest.json"
PUBLIC_VERIFIER_MANIFEST_PATH = ROOT / "artifacts" / "public_verifier_bundle" / "bundle_manifest.json"
PUBLIC_VERIFIER_SUMMARY_PATH = ROOT / "artifacts" / "public_verifier_bundle" / "verification_summary.json"

SECRET_HINTS = (
    "secret",
    "private_key",
    "mnemonic",
    "seed",
    "api_key",
    "token",
    "password",
)

PUBLIC_TEXT_REPLACEMENTS = {
    "explorer-confirmed": "explorer confirmation pending",
    "mainnet-ready": "mainnet not claimed",
    "production settlement": "production-grade settlement",
    "immutable blockchain proof": "immutable-proof claim",
    "investment performance verification": "investment-return verification",
    "trustless-blockchain-proof": "independent-network-proof",
    "trustless blockchain proof": "independent network proof",
    "trustless": "independent-network",
}


def now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def environment_mode() -> str:
    return os.getenv("ANVIANTA_ENV", "demo")


def load_json_artifact(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.exists() or not path.is_file():
        return None, f"missing artifact: {path.relative_to(ROOT)}"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"artifact unreadable: {path.relative_to(ROOT)} ({exc})"
    if not isinstance(payload, dict):
        return None, f"artifact is not a JSON object: {path.relative_to(ROOT)}"
    return payload, None


def sanitize_payload(value: Any) -> Any:
    if isinstance(value, dict):
        clean: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key).lower()
            if any(hint in key_text for hint in SECRET_HINTS):
                clean[key] = "[redacted]"
            else:
                clean[key] = sanitize_payload(item)
        return clean
    if isinstance(value, list):
        return [sanitize_payload(item) for item in value[:100]]
    if isinstance(value, str):
        if str(ROOT) in value:
            value = value.replace(str(ROOT), ".")
        for needle, replacement in PUBLIC_TEXT_REPLACEMENTS.items():
            value = value.replace(needle, replacement)
        lowered = value.lower()
        if any(hint in lowered for hint in SECRET_HINTS) and len(value) > 24:
            return "[redacted]"
    return value


def artifact_response(path: Path, *, artifact_type: str, summary: dict[str, Any]) -> dict[str, Any]:
    payload, warning = load_json_artifact(path)
    base: dict[str, Any] = {
        "schema_version": "anvianta.reviewer_artifact_api.v1",
        "artifact_type": artifact_type,
        "status": "missing" if warning else "present",
        "path": str(path.relative_to(ROOT)),
        "generated_at": now_iso(),
        "summary": summary,
        "warning": warning,
    }
    if payload is not None:
        base["artifact"] = sanitize_payload(payload)
    return base


def release_summary() -> dict[str, Any]:
    payload, warning = load_json_artifact(RELEASE_SUMMARY_PATH)
    summary = {
        "release_gate_status": payload.get("status") if payload else "missing",
        "safe_interpretation": payload.get("safe_interpretation") if payload else None,
        "warnings_count": len(payload.get("warnings", [])) if payload else 0,
        "failures_count": len(payload.get("failures", [])) if payload else 0,
        "public_verifier_bundle_counts": payload.get("public_verifier_bundle_counts") if payload else None,
        "public_verifier_bundle_integrity": sanitize_payload(payload.get("public_verifier_bundle_integrity")) if payload else None,
    }
    return artifact_response(RELEASE_SUMMARY_PATH, artifact_type="release_summary", summary=summary) | {"warning": warning}


def evidence_pack() -> dict[str, Any]:
    payload, warning = load_json_artifact(EVIDENCE_PACK_PATH)
    verifier_manifest, _ = load_json_artifact(PUBLIC_VERIFIER_MANIFEST_PATH)
    verifier_summary, _ = load_json_artifact(PUBLIC_VERIFIER_SUMMARY_PATH)
    summary = {
        "evidence_pack_status": payload.get("status") if payload else "missing",
        "aggregate_evidence_pack_hash": payload.get("aggregate_evidence_pack_hash") if payload else None,
        "included_files_count": len(payload.get("included_files", [])) if payload else 0,
        "missing_files_count": len(payload.get("missing_files", [])) if payload else 0,
        "evidence_counts": sanitize_payload(payload.get("evidence_counts")) if payload else None,
        "keeta_anchor_evidence": sanitize_payload(payload.get("keeta_anchor_evidence")) if payload else None,
        "public_verifier_bundle_counts": verifier_manifest.get("included_record_counts") if verifier_manifest else None,
        "public_verifier_expected_counts": verifier_manifest.get("expected_record_counts") if verifier_manifest else None,
        "public_verifier_integrity": sanitize_payload(verifier_manifest.get("integrity_checks")) if verifier_manifest else None,
        "public_verifier_checked_counts": verifier_summary.get("checked_counts") if verifier_summary else None,
    }
    return artifact_response(EVIDENCE_PACK_PATH, artifact_type="evidence_pack", summary=summary) | {"warning": warning}


def keeta_receipt() -> dict[str, Any]:
    receipt_summary = summarize_keeta_receipt(KEETA_RECEIPT_PATH)
    response = artifact_response(
        KEETA_RECEIPT_PATH,
        artifact_type="keeta_receipt",
        summary={
            "verification_result": receipt_summary.get("verification_result"),
            "confidence": receipt_summary.get("confidence"),
            "payload_hash": receipt_summary.get("payload_hash"),
            "set_info_block_hash": receipt_summary.get("set_info_block_hash"),
            "temporal_metadata": sanitize_payload(receipt_summary.get("temporal_metadata")),
            "temporal_evidence_statement": receipt_summary.get("temporal_evidence_statement"),
            "explorer_confirmed": bool(receipt_summary.get("explorer_confirmed") is True),
            "qualifies_as_positive_evidence": receipt_summary.get("qualifies_as_positive_evidence"),
            "claim": "SDK-state payload-hash confirmed on Keeta testnet"
            if receipt_summary.get("qualifies_as_positive_evidence")
            else "Keeta receipt unavailable or not positive evidence",
            "limitation": "Explorer confirmation pending",
        },
    )
    response["receipt_evidence_summary"] = sanitize_payload(receipt_summary)
    return response


def keeta_report() -> dict[str, Any]:
    payload, warning = load_json_artifact(KEETA_REPORT_PATH)
    summary = {
        "verification_result": payload.get("verification_result") if payload else "missing",
        "confidence": payload.get("confidence") if payload else None,
        "payload_hash": payload.get("payload_hash") if payload else None,
        "set_info_block_hash": payload.get("set_info_block_hash") if payload else None,
        "temporal_metadata": sanitize_payload(payload.get("temporal_metadata")) if payload else None,
        "temporal_evidence_statement": payload.get("temporal_evidence_statement") if payload else None,
        "explorer_confirmed": bool(payload.get("explorer_confirmed") is True) if payload else False,
    }
    return artifact_response(KEETA_REPORT_PATH, artifact_type="keeta_report", summary=summary) | {"warning": warning}


def leaderboard_confidence() -> dict[str, Any]:
    payload, warning = load_json_artifact(LEADERBOARD_CONFIDENCE_PATH)
    summary = {
        "confidence_status": "available" if payload else "missing",
        "verified_entries_count": len(payload.get("verified_entries", [])) if payload else 0,
        "experimental_entries_count": len(payload.get("experimental_entries", [])) if payload else 0,
        "warnings": payload.get("warnings", []) if payload else ["missing leaderboard confidence artifact"],
        "minimum_sample_policy_summary": payload.get("minimum_sample_policy_summary") if payload else None,
        "confidence_band_note": "Leaderboard verification does not imply alpha, profitability, or strong strategy quality.",
    }
    return artifact_response(
        LEADERBOARD_CONFIDENCE_PATH,
        artifact_type="leaderboard_confidence",
        summary=sanitize_payload(summary),
    ) | {"warning": warning}


def submission_readiness() -> dict[str, Any]:
    payload, warning = load_json_artifact(SUBMISSION_READINESS_PATH)
    summary = {
        "summary": payload.get("summary") if payload else "missing",
        "claims_allowed": payload.get("claims_allowed") if payload else [],
        "claims_not_made": payload.get("claims_not_made") if payload else [],
    }
    return artifact_response(SUBMISSION_READINESS_PATH, artifact_type="submission_readiness", summary=sanitize_payload(summary)) | {"warning": warning}


def reviewer_status() -> dict[str, Any]:
    release = release_summary()
    pack = evidence_pack()
    receipt = keeta_receipt()
    leaderboard = leaderboard_confidence()
    warnings = [
        item.get("warning")
        for item in (release, pack, receipt, leaderboard)
        if item.get("warning")
    ]
    return {
        "schema_version": "anvianta.reviewer_status.v1",
        "service": "ANVIANTA",
        "status": "ok" if not warnings else "warn",
        "environment_mode": environment_mode(),
        "timestamp": now_iso(),
        "release_gate_status": release["summary"].get("release_gate_status"),
        "evidence_pack_status": pack["summary"].get("evidence_pack_status"),
        "keeta_receipt_status": receipt["summary"].get("verification_result") or "missing",
        "keeta_receipt_confidence": receipt["summary"].get("confidence"),
        "explorer_confirmed": False,
        "leaderboard_confidence_status": leaderboard["summary"].get("confidence_status"),
        "public_reviewer_hub_url": os.getenv("ANVIANTA_PUBLIC_REVIEWER_HUB_URL", PUBLIC_REVIEWER_HUB_URL),
        "public_repo_url": os.getenv("ANVIANTA_PUBLIC_REPO_URL", PUBLIC_REVIEWER_REPO_URL),
        "warnings": warnings,
        "limitations": [
            "Keeta evidence is SDK-state payload-hash confirmation on testnet only.",
            "Explorer confirmation pending.",
            "No mainnet, production-grade settlement, or investment-return claim is made.",
        ],
    }


def reviewer_overview() -> dict[str, Any]:
    return {
        "schema_version": "anvianta.reviewer_overview.v1",
        "generated_at": now_iso(),
        "status": reviewer_status(),
        "release_summary": release_summary()["summary"],
        "evidence_pack": evidence_pack()["summary"],
        "keeta_receipt": keeta_receipt()["summary"],
        "keeta_report": keeta_report()["summary"],
        "leaderboard_confidence": leaderboard_confidence()["summary"],
        "submission_readiness": submission_readiness()["summary"],
    }
