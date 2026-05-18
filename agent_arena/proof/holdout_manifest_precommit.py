from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.kernel.artifact_hashing import sha256_file

SAFE_CLAIMS = [
    "Holdout manifest precommit reduces retroactive holdout rewrite risk.",
    "Verification detects holdout manifest changes after precommit generation.",
]

FORBIDDEN_CLAIMS = [
    "immutable timing proof",
    "holdout leakage is impossible",
    "trustless holdout verification",
]

LIMITATIONS = [
    "Precommit record does not prove external timing unless mirrored externally before evaluation.",
    "Precommit record does not prove dataset independence.",
    "Precommit record does not remove operator trust.",
]


def build_holdout_manifest_precommit(*, holdout_manifest_path: Path, aggregate_root_hash: str | None = None, generated_at: str | None = None) -> dict[str, Any]:
    manifest_exists = holdout_manifest_path.exists() and holdout_manifest_path.is_file()
    manifest_payload: dict[str, Any] = {}
    if manifest_exists:
        manifest_payload = json.loads(holdout_manifest_path.read_text(encoding="utf-8"))

    return {
        "schema_version": "agent_arena.holdout_manifest_precommit.v1",
        "generated_at": generated_at or datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "holdout_manifest_path": str(holdout_manifest_path),
        "holdout_manifest_sha256": sha256_file(holdout_manifest_path) if manifest_exists else None,
        "dataset_id": manifest_payload.get("manifest_id") if manifest_exists else None,
        "context_window_id": None,
        "split_policy_version": manifest_payload.get("schema_version") if manifest_exists else None,
        "outcome_release_policy": "holdout_manifest_controls_outcome_release_fields",
        "precommit_status": "READY" if manifest_exists else "MISSING_MANIFEST",
        "aggregate_root_hash_inclusion_reference": aggregate_root_hash,
        "limitations": LIMITATIONS,
        "safe_claims": SAFE_CLAIMS,
        "forbidden_claims": FORBIDDEN_CLAIMS,
    }


def verify_holdout_manifest_precommit(*, holdout_manifest_path: Path, precommit_path: Path) -> dict[str, Any]:
    failures: list[str] = []
    warnings: list[str] = []

    if not precommit_path.exists():
        warnings.append("precommit record missing")
        return {
            "schema_version": "agent_arena.holdout_manifest_precommit_verification.v1",
            "status": "WARN",
            "warnings": warnings,
            "failures": failures,
            "checked_manifest_path": str(holdout_manifest_path),
            "checked_precommit_path": str(precommit_path),
        }

    try:
        precommit = json.loads(precommit_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {
            "schema_version": "agent_arena.holdout_manifest_precommit_verification.v1",
            "status": "FAIL",
            "warnings": warnings,
            "failures": [f"malformed precommit json: {exc}"],
            "checked_manifest_path": str(holdout_manifest_path),
            "checked_precommit_path": str(precommit_path),
        }

    expected_hash = precommit.get("holdout_manifest_sha256")
    if not holdout_manifest_path.exists():
        failures.append("holdout manifest missing")
    else:
        actual_hash = sha256_file(holdout_manifest_path)
        if actual_hash != expected_hash:
            failures.append(f"holdout manifest hash mismatch: expected={expected_hash} actual={actual_hash}")

    return {
        "schema_version": "agent_arena.holdout_manifest_precommit_verification.v1",
        "status": "FAIL" if failures else "PASS",
        "warnings": warnings,
        "failures": failures,
        "checked_manifest_path": str(holdout_manifest_path),
        "checked_precommit_path": str(precommit_path),
    }
