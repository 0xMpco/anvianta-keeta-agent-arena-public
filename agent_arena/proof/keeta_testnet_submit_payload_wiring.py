from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_account_info_fixture_v1 import KeetaSetInfoAccountInfoFixtureV1
from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import (
    KeetaTestnetSubmitPayloadWiringBuildResultV1,
    KeetaTestnetSubmitPayloadWiringManifestV1,
    KeetaTestnetSubmitPayloadWiringStatusV1,
    KeetaTestnetSubmitPayloadWiringV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_account_info_fixture import (
    build_keeta_set_info_account_info_fixture,
    validate_keeta_set_info_account_info_fixture,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_payload_wiring" / "keeta_testnet_submit_payload_wiring.json"
)
DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_payload_wiring" / "keeta_testnet_submit_payload_wiring_manifest.json"
)
ALLOWED_CANDIDATE_TYPES = {"METADATA_STRING", "MINIMAL_REQUIRED_FIELDS"}
REJECTED_CANDIDATE_TYPES = {"METADATA_OBJECT"}


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_wiring_hash(wiring: KeetaTestnetSubmitPayloadWiringV1) -> str:
    material = wiring.model_dump(mode="json")
    material["wiring_hash"] = None
    return canonical_json_hash(material)


def _contains_secret_marker(obj: Any) -> bool:
    sensitive_keys = {"anvianta_keeta_seed", "private_key", "secret_key", "mnemonic", "passphrase", "wallet_seed"}
    sensitive_value_markers = ("anvianta_keeta_seed=", "-----begin private key-----")

    def _walk(value: Any) -> bool:
        if isinstance(value, str):
            lowered = value.lower()
            return any(marker in lowered for marker in sensitive_value_markers)
        if isinstance(value, dict):
            for key, item in value.items():
                if str(key).lower() in sensitive_keys:
                    return True
                if _walk(item):
                    return True
            return False
        if isinstance(value, list):
            return any(_walk(v) for v in value)
        return False

    return _walk(obj)


def build_keeta_testnet_submit_payload_wiring(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    fixture: KeetaSetInfoAccountInfoFixtureV1 | None = None,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitPayloadWiringV1:
    ts = (generated_at or payload.generated_at).astimezone(UTC).replace(microsecond=0)
    resolved_fixture = fixture or build_keeta_set_info_account_info_fixture(payload=payload, generated_at=ts)
    fixture_validation = validate_keeta_set_info_account_info_fixture(fixture=resolved_fixture)

    errors: list[str] = []
    warnings: list[str] = []
    unknowns: list[str] = list(resolved_fixture.unknowns)

    selected = None
    for candidate in resolved_fixture.candidates:
        if candidate.candidate_type in ALLOWED_CANDIDATE_TYPES and candidate.local_validation_passed:
            selected = candidate
            if candidate.candidate_type == "METADATA_STRING":
                break

    if selected is None:
        errors.append("No valid conservative fixture candidate is available for payload wiring.")

    rejected_candidate_types = sorted({candidate.candidate_type for candidate in resolved_fixture.candidates if candidate.candidate_type in REJECTED_CANDIDATE_TYPES})
    if "METADATA_OBJECT" in rejected_candidate_types:
        warnings.append("METADATA_OBJECT candidate is rejected for conservative submit wiring.")

    if not fixture_validation.local_typescript_typecheck_performed:
        errors.append("Fixture must have local TypeScript typecheck evidence before submit payload wiring.")
    if fixture_validation.status == "INVALID_CANDIDATE":
        errors.append("Fixture validation status is INVALID_CANDIDATE.")
    if _contains_secret_marker(resolved_fixture.model_dump(mode="json")):
        errors.append("Fixture contains forbidden secret-like marker.")

    if selected is not None and _contains_secret_marker(selected.info_payload):
        errors.append("Selected fixture candidate contains forbidden secret-like marker.")
    if selected is not None and selected.candidate_type == "METADATA_OBJECT":
        errors.append("METADATA_OBJECT is not allowed for submit payload wiring.")

    if resolved_fixture.status.status == "PLACEHOLDER_ONLY":
        status_value = "PLACEHOLDER_ONLY"
    elif errors and selected is None:
        status_value = "BLOCKED_NO_VALID_FIXTURE"
    elif errors:
        status_value = "BLOCKED_UNSAFE_FIXTURE"
    else:
        status_value = "WIRED_DRY_RUN_READY"

    status = KeetaTestnetSubmitPayloadWiringStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(status_value == "WIRED_DRY_RUN_READY"),
        selected_candidate_type=(selected.candidate_type if selected else None),
        selected_candidate_id=(selected.candidate_id if selected else None),
        fixture_typecheck_performed=fixture_validation.local_typescript_typecheck_performed,
        fixture_safe=(len(errors) == 0),
        errors=errors,
        warnings=list(dict.fromkeys(warnings)),
        unknowns=list(dict.fromkeys(unknowns)),
    )

    info_arg = selected.info_payload if selected else {}
    submit_argument_preview = {
        "method": "UserClient.setInfo",
        "info_arg": info_arg,
        "options_arg": None,
        "note": "Preview only for guarded sandbox. Non-executable metadata wiring artifact.",
    }

    wiring = KeetaTestnetSubmitPayloadWiringV1(
        generated_at=ts,
        source_payload_schema_version=payload.schema_version,
        source_payload_hash=canonical_json_hash(payload.model_dump(mode="json")),
        source_metadata_hash=payload.metadata_hash,
        source_fixture_status=resolved_fixture.status.status,
        source_fixture_hash=resolved_fixture.fixture_hash,
        source_call_shape_hash=resolved_fixture.call_shape_hash,
        info_arg=info_arg,
        options_arg=None,
        selected_candidate_type=(selected.candidate_type if selected else None),  # type: ignore[arg-type]
        selected_candidate_id=(selected.candidate_id if selected else None),
        rejected_candidate_types=rejected_candidate_types,
        submit_argument_preview=submit_argument_preview,
        status=status,
        wiring_hash="sha256:pending",
    )
    wiring.wiring_hash = _compute_wiring_hash(wiring)
    return wiring


def validate_keeta_testnet_submit_payload_wiring(
    *,
    wiring: KeetaTestnetSubmitPayloadWiringV1,
) -> KeetaTestnetSubmitPayloadWiringStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    if wiring.method != "UserClient.setInfo":
        errors.append("method must be UserClient.setInfo")
    if not wiring.no_submit_performed:
        errors.append("no_submit_performed must be true")
    if not wiring.no_network_call_performed:
        errors.append("no_network_call_performed must be true")
    if not wiring.no_blockchain_write_performed:
        errors.append("no_blockchain_write_performed must be true")
    if not wiring.no_private_key_handling:
        errors.append("no_private_key_handling must be true")

    if wiring.selected_candidate_type == "METADATA_OBJECT":
        errors.append("METADATA_OBJECT cannot be selected for submit payload wiring")
    if wiring.selected_candidate_type and wiring.selected_candidate_type not in ALLOWED_CANDIDATE_TYPES:
        errors.append("selected candidate type must be METADATA_STRING or MINIMAL_REQUIRED_FIELDS")

    if wiring.selected_candidate_type and not wiring.status.fixture_typecheck_performed:
        errors.append("fixture_typecheck_performed must be true when selecting candidate")

    if _contains_secret_marker(wiring.model_dump(mode="json")):
        errors.append("wiring contains forbidden secret-like marker")

    expected_hash = _compute_wiring_hash(wiring)
    if wiring.wiring_hash != expected_hash:
        errors.append("wiring_hash mismatch")

    current_status = wiring.status.status
    valid = len(errors) == 0 and current_status == "WIRED_DRY_RUN_READY"
    return KeetaTestnetSubmitPayloadWiringStatusV1(
        status=current_status,
        valid=valid,
        selected_candidate_type=wiring.selected_candidate_type,
        selected_candidate_id=wiring.selected_candidate_id,
        fixture_typecheck_performed=wiring.status.fixture_typecheck_performed,
        fixture_safe=(len(errors) == 0),
        errors=errors,
        warnings=list(dict.fromkeys([*wiring.status.warnings, *warnings])),
        unknowns=wiring.status.unknowns,
    )


def build_keeta_testnet_submit_payload_wiring_manifest(
    *,
    wiring: KeetaTestnetSubmitPayloadWiringV1,
    validation: KeetaTestnetSubmitPayloadWiringStatusV1,
    wiring_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitPayloadWiringManifestV1:
    ts = (generated_at or wiring.generated_at).astimezone(UTC).replace(microsecond=0)
    wiring_size_bytes = _size_bytes(wiring.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_testnet_submit_payload_wiring_manifest.v1",
        "wiring_path": str(wiring_path),
        "wiring_hash": wiring.wiring_hash,
        "wiring_size_bytes": wiring_size_bytes,
        "status": validation.status,
        "selected_candidate_type": wiring.selected_candidate_type,
    }
    return KeetaTestnetSubmitPayloadWiringManifestV1(
        generated_at=ts,
        wiring_path=str(wiring_path),
        wiring_hash=wiring.wiring_hash,
        wiring_size_bytes=wiring_size_bytes,
        status=validation.status,
        selected_candidate_type=wiring.selected_candidate_type,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_testnet_submit_payload_wiring(
    *,
    wiring: KeetaTestnetSubmitPayloadWiringV1,
    wiring_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH,
    manifest_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitPayloadWiringBuildResultV1:
    validation = validate_keeta_testnet_submit_payload_wiring(wiring=wiring)
    manifest = build_keeta_testnet_submit_payload_wiring_manifest(
        wiring=wiring,
        validation=validation,
        wiring_path=wiring_path,
        generated_at=generated_at,
    )

    wiring_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    wiring_path.write_text(
        json.dumps(wiring.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaTestnetSubmitPayloadWiringBuildResultV1(
        wiring=wiring,
        validation=validation,
        manifest=manifest,
    )
