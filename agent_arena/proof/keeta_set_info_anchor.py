from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_anchor_v1 import (
    KeetaSetInfoAnchorBuildResultV1,
    KeetaSetInfoAnchorManifestV1,
    KeetaSetInfoAnchorPayloadV1,
    KeetaSetInfoAnchorValidationResultV1,
    KeetaSetInfoLedgerHashesV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH = (
    ROOT / "artifacts" / "keeta_set_info_anchor" / "keeta_set_info_anchor_payload.json"
)
DEFAULT_KEETA_SET_INFO_ANCHOR_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_set_info_anchor" / "keeta_set_info_anchor_manifest.json"
)
DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES = 4096
DEFAULT_NOTE = "Local deterministic proof metadata. No live trading. No real funds."


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _payload_size_bytes(payload: KeetaSetInfoAnchorPayloadV1) -> int:
    return len(_canonical_json_text(payload.model_dump(mode="json")).encode("utf-8"))


def _compute_metadata_hash(payload: KeetaSetInfoAnchorPayloadV1) -> str:
    material = payload.model_dump(mode="json")
    material["metadata_hash"] = None
    return canonical_json_hash(material)


def _all_hashes(payload: KeetaSetInfoAnchorPayloadV1) -> dict[str, str | None]:
    return {
        "artifact_hash": payload.artifact_hash,
        "decision_intake_ledger_hash": payload.ledger_hashes.decision_intake_ledger_hash,
        "demo_account_execution_ledger_hash": payload.ledger_hashes.demo_account_execution_ledger_hash,
        "performance_timeline_hash": payload.ledger_hashes.performance_timeline_hash,
        "scorecard_hash": payload.ledger_hashes.scorecard_hash,
        "leaderboard_hash": payload.ledger_hashes.leaderboard_hash,
        "public_dashboard_bundle_hash": payload.ledger_hashes.public_dashboard_bundle_hash,
        "previous_anchor_hash": payload.previous_anchor_hash,
    }


def build_keeta_set_info_anchor_payload(
    *,
    artifact_type: str,
    artifact_hash: str,
    artifact_schema_version: str,
    decision_intake_ledger_hash: str,
    demo_account_execution_ledger_hash: str,
    performance_timeline_hash: str,
    scorecard_hash: str,
    leaderboard_hash: str,
    public_dashboard_bundle_hash: str,
    generated_at: datetime | None = None,
    previous_anchor_hash: str | None = None,
    note: str = DEFAULT_NOTE,
) -> KeetaSetInfoAnchorPayloadV1:
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    payload = KeetaSetInfoAnchorPayloadV1(
        artifact_type=artifact_type,  # type: ignore[arg-type]
        artifact_hash=artifact_hash,
        artifact_schema_version=artifact_schema_version,
        generated_at=ts,
        ledger_hashes=KeetaSetInfoLedgerHashesV1(
            decision_intake_ledger_hash=decision_intake_ledger_hash,
            demo_account_execution_ledger_hash=demo_account_execution_ledger_hash,
            performance_timeline_hash=performance_timeline_hash,
            scorecard_hash=scorecard_hash,
            leaderboard_hash=leaderboard_hash,
            public_dashboard_bundle_hash=public_dashboard_bundle_hash,
        ),
        note=note,
        previous_anchor_hash=previous_anchor_hash,
        metadata_hash="sha256:pending",
    )
    payload.metadata_hash = _compute_metadata_hash(payload)
    return payload


def validate_keeta_set_info_anchor_payload(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    max_payload_size_bytes: int = DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES,
) -> KeetaSetInfoAnchorValidationResultV1:
    errors: list[str] = []
    warnings: list[str] = []

    if max_payload_size_bytes <= 0:
        errors.append("max_payload_size_bytes must be greater than zero")

    for key, value in _all_hashes(payload).items():
        if key == "previous_anchor_hash" and value is None:
            continue
        if value is None or not str(value).strip():
            errors.append(f"missing hash value: {key}")
            continue
        if not str(value).startswith("sha256:"):
            errors.append(f"invalid hash format for {key}: expected sha256:*")

    expected_metadata_hash = _compute_metadata_hash(payload)
    metadata_hash_matches = payload.metadata_hash == expected_metadata_hash
    if not metadata_hash_matches:
        errors.append("metadata_hash does not match canonical deterministic hash")

    serialized = _canonical_json_text(payload.model_dump(mode="json"))
    size_bytes = len(serialized.encode("utf-8"))
    if size_bytes > max_payload_size_bytes:
        errors.append(
            f"payload size exceeds max size guard: size={size_bytes} max={max_payload_size_bytes}"
        )

    lower = serialized.lower()
    if "private_key" in lower or "anvianta_keeta_seed" in lower or "mnemonic" in lower:
        errors.append("payload appears to contain sensitive secret-like markers")

    if len(payload.note) > 240:
        warnings.append("note field is long; keep metadata compact for setInfo usage")

    return KeetaSetInfoAnchorValidationResultV1(
        valid=(len(errors) == 0),
        errors=errors,
        warnings=warnings,
        payload_size_bytes=size_bytes,
        max_payload_size_bytes=max_payload_size_bytes,
        metadata_hash_matches=metadata_hash_matches,
    )


def build_keeta_set_info_anchor_manifest(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    validation: KeetaSetInfoAnchorValidationResultV1,
    payload_path: Path = DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoAnchorManifestV1:
    ts = (generated_at or payload.generated_at).astimezone(UTC).replace(microsecond=0)
    payload_obj = payload.model_dump(mode="json")
    payload_hash = canonical_json_hash(payload_obj)
    manifest_payload = {
        "schema_version": "agent_arena.keeta_set_info_anchor_manifest.v1",
        "payload_path": str(payload_path),
        "payload_size_bytes": validation.payload_size_bytes,
        "payload_hash": payload_hash,
        "metadata_hash": payload.metadata_hash,
        "validation_ok": validation.valid,
        "max_payload_size_bytes": validation.max_payload_size_bytes,
    }
    return KeetaSetInfoAnchorManifestV1(
        generated_at=ts,
        payload_path=str(payload_path),
        payload_size_bytes=validation.payload_size_bytes,
        payload_hash=payload_hash,
        metadata_hash=payload.metadata_hash,
        validation_ok=validation.valid,
        max_payload_size_bytes=validation.max_payload_size_bytes,
        manifest_hash=canonical_json_hash(manifest_payload),
    )


def export_keeta_set_info_anchor_payload(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    payload_path: Path = DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_ANCHOR_MANIFEST_PATH,
    max_payload_size_bytes: int = DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES,
    generated_at: datetime | None = None,
) -> KeetaSetInfoAnchorBuildResultV1:
    validation = validate_keeta_set_info_anchor_payload(
        payload=payload,
        max_payload_size_bytes=max_payload_size_bytes,
    )
    manifest = build_keeta_set_info_anchor_manifest(
        payload=payload,
        validation=validation,
        payload_path=payload_path,
        generated_at=generated_at,
    )

    payload_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload_path.write_text(json.dumps(payload.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return KeetaSetInfoAnchorBuildResultV1(
        payload=payload,
        validation=validation,
        manifest=manifest,
    )
