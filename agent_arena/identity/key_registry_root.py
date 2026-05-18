from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file

SAFE_CLAIMS = [
    "Key registry root publication provides key-transparency-lite tamper-evidence.",
    "Publication verification detects registry or audit log drift for a given snapshot.",
]

FORBIDDEN_CLAIMS = [
    "decentralized identity",
    "trustless identity",
    "immutable key history proof",
    "blockchain identity",
]

LIMITATIONS = [
    "This publication does not remove operator control of registry writes.",
    "This publication does not prove omitted keys are impossible without external mirror history.",
    "This publication does not provide decentralized identity guarantees.",
]


def _last_event_hash(audit_log_path: Path) -> str | None:
    if not audit_log_path.exists():
        return None
    lines = [line for line in audit_log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        return None
    last = json.loads(lines[-1])
    return last.get("event_hash") if isinstance(last, dict) else None


def build_key_registry_root_publication(*, registry_path: Path, audit_log_path: Path, generated_at: str | None = None) -> dict[str, Any]:
    registry_exists = registry_path.exists() and registry_path.is_file()
    audit_exists = audit_log_path.exists() and audit_log_path.is_file()

    registry_payload: dict[str, Any] = {}
    if registry_exists:
        registry_payload = json.loads(registry_path.read_text(encoding="utf-8"))
    keys = registry_payload.get("keys", []) if isinstance(registry_payload, dict) else []

    active = 0
    revoked = 0
    rotated = 0
    for row in keys:
        if not isinstance(row, dict):
            continue
        status = str(row.get("status") or "")
        if status == "active":
            active += 1
        elif status == "revoked":
            revoked += 1
        elif status == "rotated":
            rotated += 1

    registry_sha = sha256_file(registry_path) if registry_exists else None
    audit_sha = sha256_file(audit_log_path) if audit_exists else None
    registry_root_hash = canonical_json_hash({"registry_sha256": registry_sha, "audit_log_sha256": audit_sha})

    return {
        "schema_version": "agent_arena.key_registry_root_publication.v1",
        "generated_at": generated_at or datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "registry_path": str(registry_path),
        "registry_sha256": registry_sha,
        "audit_log_path": str(audit_log_path),
        "audit_log_sha256": audit_sha,
        "active_key_count": active,
        "revoked_key_count": revoked,
        "rotated_key_count": rotated,
        "last_audit_event_hash": _last_event_hash(audit_log_path),
        "registry_root_hash": registry_root_hash,
        "limitations": LIMITATIONS,
        "safe_claims": SAFE_CLAIMS,
        "forbidden_claims": FORBIDDEN_CLAIMS,
    }


def verify_key_registry_root_publication(*, registry_path: Path, audit_log_path: Path, publication_path: Path) -> dict[str, Any]:
    warnings: list[str] = []
    failures: list[str] = []

    if not publication_path.exists():
        failures.append("publication record missing")
        return {
            "schema_version": "agent_arena.key_registry_root_publication_verification.v1",
            "status": "FAIL",
            "warnings": warnings,
            "failures": failures,
        }

    try:
        publication = json.loads(publication_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        failures.append(f"malformed publication json: {exc}")
        return {
            "schema_version": "agent_arena.key_registry_root_publication_verification.v1",
            "status": "FAIL",
            "warnings": warnings,
            "failures": failures,
        }

    expected_registry = publication.get("registry_sha256")
    expected_audit = publication.get("audit_log_sha256")
    if not registry_path.exists():
        failures.append("registry file missing")
    else:
        actual_registry = sha256_file(registry_path)
        if actual_registry != expected_registry:
            failures.append(f"registry hash mismatch: expected={expected_registry} actual={actual_registry}")

    if not audit_log_path.exists():
        failures.append("audit log file missing")
    else:
        actual_audit = sha256_file(audit_log_path)
        if actual_audit != expected_audit:
            failures.append(f"audit log hash mismatch: expected={expected_audit} actual={actual_audit}")

        expected_last_hash = publication.get("last_audit_event_hash")
        actual_last_hash = _last_event_hash(audit_log_path)
        if expected_last_hash != actual_last_hash:
            failures.append(f"last audit event hash mismatch: expected={expected_last_hash} actual={actual_last_hash}")

    expected_root = publication.get("registry_root_hash")
    actual_root = canonical_json_hash({
        "registry_sha256": sha256_file(registry_path) if registry_path.exists() else None,
        "audit_log_sha256": sha256_file(audit_log_path) if audit_log_path.exists() else None,
    })
    if expected_root != actual_root:
        failures.append(f"registry root hash mismatch: expected={expected_root} actual={actual_root}")

    return {
        "schema_version": "agent_arena.key_registry_root_publication_verification.v1",
        "status": "FAIL" if failures else "PASS",
        "warnings": warnings,
        "failures": failures,
    }
