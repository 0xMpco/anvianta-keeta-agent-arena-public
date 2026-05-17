from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from agent_arena.contracts.commit_reveal import DecisionCommitmentV1, DecisionRevealV1
from agent_arena.contracts.commit_reveal_audit import CommitRevealAuditArtifactV1
from agent_arena.contracts.public_verifier_bundle import PublicVerifierBundleManifestV1


def _sha256(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _strip_nondeterministic_decision_fields(decision_payload: dict[str, Any]) -> dict[str, Any]:
    excluded = {"generated_at", "status", "signature"}
    return {str(k): v for k, v in decision_payload.items() if k not in excluded}


def _nonce_hash(nonce: str) -> str:
    return f"sha256:{hashlib.sha256(nonce.encode('utf-8')).hexdigest()}"


def _compute_reveal_payload_hash(*, decision_payload: dict[str, Any]) -> str:
    return _sha256(_strip_nondeterministic_decision_fields(decision_payload))


def _compute_commit_payload_hash(*, decision_payload: dict[str, Any], nonce: str) -> str:
    payload_hash = _compute_reveal_payload_hash(decision_payload=decision_payload)
    return _sha256({"decision_payload_hash": payload_hash, "nonce_hash": _nonce_hash(nonce)})


def _compute_commitment_hash(
    *,
    agent_id: str,
    public_key_id: str,
    round_id: str,
    context_window_id: str,
    commit_payload_hash: str,
    commit_deadline,
    reveal_deadline,
) -> str:
    material: dict[str, Any] = {
        "agent_id": agent_id,
        "public_key_id": public_key_id,
        "round_id": round_id,
        "context_window_id": context_window_id,
        "commit_payload_hash": commit_payload_hash,
        "commit_deadline": commit_deadline.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "reveal_deadline": reveal_deadline.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    return _sha256(material)


def _compute_commitment_hash_legacy_v1(
    *,
    agent_id: str,
    public_key_id: str,
    round_id: str,
    context_window_id: str,
    commit_payload_hash: str,
) -> str:
    material: dict[str, Any] = {
        "agent_id": agent_id,
        "public_key_id": public_key_id,
        "round_id": round_id,
        "context_window_id": context_window_id,
        "commit_payload_hash": commit_payload_hash,
    }
    return _sha256(material)


def _compute_commit_reveal_audit_artifact_hash(artifact: CommitRevealAuditArtifactV1) -> str:
    canonical = artifact.model_dump(mode="json")
    canonical.pop("generated_at", None)
    canonical.pop("artifact_hash", None)
    return _sha256(canonical)


def _compute_bundle_hash(manifest: PublicVerifierBundleManifestV1) -> str:
    payload = manifest.model_dump(mode="json")
    payload.pop("created_at", None)
    payload.pop("bundle_hash", None)
    return _sha256(payload)


def _verify_signed_payload(*, decision_payload: dict[str, Any], keys_by_id: dict[str, str]) -> None:
    algorithm = str(decision_payload.get("signing_algorithm") or "")
    if algorithm == "LEGACY_UNSIGNED_DEMO_ONLY":
        raise ValueError("legacy_unsigned_demo_only_record")
    if algorithm != "ED25519":
        raise ValueError(f"unsupported_signing_algorithm:{algorithm or '<missing>'}")

    signature = decision_payload.get("signature")
    public_key_id = decision_payload.get("public_key_id")
    if not isinstance(signature, str) or not isinstance(public_key_id, str):
        raise ValueError("missing_signature_or_public_key_id")

    public_key_b64 = keys_by_id.get(public_key_id)
    if public_key_b64 is None:
        raise ValueError(f"unknown_public_key_id:{public_key_id}")

    canonical = {str(k): v for k, v in decision_payload.items() if k not in {"payload_hash", "signature"}}
    canonical_bytes = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    payload_hash = f"sha256:{hashlib.sha256(canonical_bytes).hexdigest()}"
    if payload_hash != decision_payload.get("payload_hash"):
        raise ValueError("payload_hash_mismatch")

    try:
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64.encode("ascii"), validate=True))
        signature_bytes = base64.b64decode(signature.encode("ascii"), validate=True)
    except Exception as exc:  # pragma: no cover
        raise ValueError(f"malformed_key_or_signature:{exc}") from exc

    try:
        public_key.verify(signature_bytes, canonical_bytes)
    except InvalidSignature as exc:
        raise ValueError("invalid_signature") from exc


def verify_bundle(bundle_dir: Path) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    warnings: list[str] = []

    manifest = PublicVerifierBundleManifestV1.model_validate(json.loads((bundle_dir / "bundle_manifest.json").read_text(encoding="utf-8")))
    if _compute_bundle_hash(manifest) != manifest.bundle_hash:
        failures.append({"reason": "bundle_hash_mismatch", "bundle_id": manifest.bundle_id})

    commitments = [DecisionCommitmentV1.model_validate(row) for row in _read_jsonl(bundle_dir / "commitments.jsonl")]
    reveals = [DecisionRevealV1.model_validate(row) for row in _read_jsonl(bundle_dir / "reveals.jsonl")]
    audits = [CommitRevealAuditArtifactV1.model_validate(row) for row in _read_jsonl(bundle_dir / "commit_reveal_audits.jsonl")]

    manifest_counts = manifest.included_record_counts or {}
    expected_counts = manifest.expected_record_counts or {}
    actual_counts = {"commitments": len(commitments), "reveals": len(reveals), "audits": len(audits)}

    for key, actual in actual_counts.items():
        if int(manifest_counts.get(key, -1)) != actual:
            failures.append({"reason": "manifest_count_mismatch", "field": key, "manifest": manifest_counts.get(key), "actual": actual})
        expected = expected_counts.get(key)
        if expected is not None and int(expected) != actual:
            failures.append({"reason": "expected_count_mismatch", "field": key, "expected": expected, "actual": actual})

    if len(commitments) == 0:
        failures.append({"reason": "empty_commitment_set"})
    if len(reveals) == 0:
        failures.append({"reason": "empty_reveal_set"})
    if len(audits) == 0:
        failures.append({"reason": "empty_audit_set"})

    keys_payload = json.loads((bundle_dir / "public_keys.json").read_text(encoding="utf-8"))
    keys_by_id = {
        str(row.get("public_key_id")): str(row.get("public_key"))
        for row in (keys_payload.get("keys") or [])
        if isinstance(row, dict)
    }

    commitment_by_id = {row.commitment_id: row for row in commitments}
    reveal_by_id = {row.commitment_id: row for row in reveals}
    audit_by_id = {row.commitment_id: row for row in audits}

    if len(commitment_by_id) != len(commitments):
        failures.append({"reason": "duplicate_commitment_ids"})

    extra_reveals = sorted(set(reveal_by_id) - set(commitment_by_id))
    extra_audits = sorted(set(audit_by_id) - set(commitment_by_id))
    if extra_reveals:
        failures.append({"reason": "orphan_reveals", "commitment_ids": extra_reveals})
    if extra_audits:
        failures.append({"reason": "orphan_audits", "commitment_ids": extra_audits})

    for commitment_id, commitment in commitment_by_id.items():
        reveal = reveal_by_id.get(commitment_id)
        if reveal is None:
            failures.append({"commitment_id": commitment_id, "reason": "missing_reveal"})
            continue

        expected_payload_hash = _compute_commit_payload_hash(decision_payload=reveal.decision_payload, nonce=reveal.nonce)
        expected_commitment_hash = _compute_commitment_hash(
            agent_id=commitment.agent_id,
            public_key_id=commitment.public_key_id,
            round_id=commitment.round_id,
            context_window_id=commitment.context_window_id,
            commit_payload_hash=expected_payload_hash,
            commit_deadline=commitment.commit_deadline,
            reveal_deadline=commitment.reveal_deadline,
        )
        legacy_hash = _compute_commitment_hash_legacy_v1(
            agent_id=commitment.agent_id,
            public_key_id=commitment.public_key_id,
            round_id=commitment.round_id,
            context_window_id=commitment.context_window_id,
            commit_payload_hash=expected_payload_hash,
        )
        if expected_commitment_hash != commitment.commitment_hash and legacy_hash != commitment.commitment_hash:
            failures.append({"commitment_id": commitment_id, "reason": "tampered_commitment"})

        try:
            _verify_signed_payload(decision_payload=reveal.decision_payload, keys_by_id=keys_by_id)
        except ValueError as exc:
            reason = str(exc)
            if reason == "legacy_unsigned_demo_only_record":
                warnings.append(f"{commitment_id}:legacy_unsigned_demo_only")
            else:
                failures.append({"commitment_id": commitment_id, "reason": "signed_payload_verification_failed", "error": reason})

        audit = audit_by_id.get(commitment_id)
        if audit is None:
            failures.append({"commitment_id": commitment_id, "reason": "missing_audit"})
            continue

        if _compute_commit_reveal_audit_artifact_hash(audit) != audit.artifact_hash:
            failures.append({"commitment_id": commitment_id, "reason": "tampered_audit_artifact"})

        expected_reveal_hash = _compute_reveal_payload_hash(decision_payload=reveal.decision_payload)
        if expected_reveal_hash != audit.reveal_payload_hash:
            failures.append({"commitment_id": commitment_id, "reason": "reveal_hash_mismatch"})

    return {
        "status": "PASS" if not failures else "FAIL",
        "checked_counts": actual_counts,
        "expected_counts": expected_counts,
        "manifest_counts": manifest_counts,
        "source_record_counts": manifest.source_record_counts,
        "integrity_checks": manifest.integrity_checks,
        "failures": failures,
        "warnings": warnings,
        "limitations": manifest.limitations,
    }
