from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_account_info_fixture_v1 import (
    KeetaSetInfoAccountInfoCandidateV1,
    KeetaSetInfoAccountInfoFixtureBuildResultV1,
    KeetaSetInfoAccountInfoFixtureManifestV1,
    KeetaSetInfoAccountInfoFixtureStatusV1,
    KeetaSetInfoAccountInfoFixtureV1,
    KeetaSetInfoAccountInfoValidationFindingV1,
)
from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_sdk_call_shape import discover_keeta_set_info_call_shape


ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = ROOT / "keeta_bridge"
DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH = (
    ROOT / "artifacts" / "keeta_set_info_account_info_fixture" / "keeta_set_info_account_info_fixture.json"
)
DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH = (
    ROOT
    / "artifacts"
    / "keeta_set_info_account_info_fixture"
    / "keeta_set_info_account_info_fixture_manifest.json"
)
SDK_LEDGER_TYPES_D_TS_PATH = (
    ROOT / "keeta_bridge" / "node_modules" / "@keetanetwork" / "keetanet-client" / "lib" / "ledger" / "types.d.ts"
)
TS_VALIDATE_SCRIPT_PATH = BRIDGE_DIR / "src" / "validate_set_info_account_info_fixture.ts"
TS_VALIDATE_DIST_SCRIPT_PATH = BRIDGE_DIR / "dist" / "validate_set_info_account_info_fixture.js"
DEFAULT_NAME = "ANVIANTA Proof Anchor"
DEFAULT_DESCRIPTION = "Deterministic ANVIANTA proof metadata anchor. No live trading. No real funds."


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_fixture_hash(fixture: KeetaSetInfoAccountInfoFixtureV1) -> str:
    material = fixture.model_dump(mode="json")
    material["fixture_hash"] = None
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


def _finding(
    finding_id: str,
    severity: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> KeetaSetInfoAccountInfoValidationFindingV1:
    return KeetaSetInfoAccountInfoValidationFindingV1(
        finding_id=finding_id,
        severity=severity,  # type: ignore[arg-type]
        message=message,
        details=details or {},
    )


def _metadata_reference_from_anchor_payload(payload: KeetaSetInfoAnchorPayloadV1) -> dict[str, Any]:
    return {
        "project": payload.project,
        "schema_version": payload.schema_version,
        "network": payload.network,
        "anchor_type": payload.anchor_type,
        "artifact_type": payload.artifact_type,
        "artifact_hash": payload.artifact_hash,
        "artifact_schema_version": payload.artifact_schema_version,
        "generated_at": payload.generated_at.isoformat().replace("+00:00", "Z"),
        "metadata_hash": payload.metadata_hash,
        "previous_anchor_hash": payload.previous_anchor_hash,
    }


def _metadata_must_be_string_by_declaration() -> tuple[bool, list[KeetaSetInfoAccountInfoValidationFindingV1], list[str]]:
    findings: list[KeetaSetInfoAccountInfoValidationFindingV1] = []
    unknowns: list[str] = []
    if not SDK_LEDGER_TYPES_D_TS_PATH.exists():
        findings.append(
            _finding(
                "sdk_ledger_types_missing",
                "WARNING",
                "SDK ledger types declaration file not found; metadata type inferred as unknown.",
                {"path": str(SDK_LEDGER_TYPES_D_TS_PATH)},
            )
        )
        unknowns.append("Could not inspect SDK declaration for metadata field type.")
        return False, findings, unknowns

    text = SDK_LEDGER_TYPES_D_TS_PATH.read_text(encoding="utf-8")
    must_be_string = "\n    metadata: string;" in text or "metadata: string;" in text
    if must_be_string:
        findings.append(
            _finding(
                "metadata_string_declared",
                "INFO",
                "Local SDK declaration indicates metadata is typed as string.",
                {"path": str(SDK_LEDGER_TYPES_D_TS_PATH)},
            )
        )
    else:
        findings.append(
            _finding(
                "metadata_string_not_proven",
                "WARNING",
                "Could not prove metadata string requirement from local declaration.",
                {"path": str(SDK_LEDGER_TYPES_D_TS_PATH)},
            )
        )
        unknowns.append("metadata field type requirement is not provable from local declarations.")
    return must_be_string, findings, unknowns


def _run_local_typescript_fixture_check(candidates: list[KeetaSetInfoAccountInfoCandidateV1]) -> tuple[bool, dict[str, Any] | None, str | None]:
    tsc = BRIDGE_DIR / "node_modules" / ".bin" / "tsc"
    node_bin = shutil.which("node")
    if not TS_VALIDATE_SCRIPT_PATH.exists() or not tsc.exists() or node_bin is None:
        return False, None, "TypeScript local checker unavailable (script, tsc, or node missing)."

    payload = [
        {
            "candidate_id": candidate.candidate_id,
            "candidate_type": candidate.candidate_type,
            "info_payload": candidate.info_payload,
        }
        for candidate in candidates
    ]

    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        tmp.write(json.dumps(payload, ensure_ascii=True))
    try:
        compile_step = subprocess.run(
            [str(tsc), "-p", "tsconfig.json"],
            cwd=str(BRIDGE_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        if compile_step.returncode != 0:
            return False, None, "TypeScript compile step failed for local fixture checker."
        if not TS_VALIDATE_DIST_SCRIPT_PATH.exists():
            return False, None, "TypeScript compile completed but dist checker script was not produced."

        done = subprocess.run(
            [node_bin, str(TS_VALIDATE_DIST_SCRIPT_PATH), str(tmp_path)],
            cwd=str(BRIDGE_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            return False, None, "TypeScript checker runtime execution failed."
        return True, json.loads(done.stdout), None
    except Exception as exc:  # pragma: no cover - defensive path
        return False, None, str(exc)
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def _candidate(
    *,
    candidate_id: str,
    candidate_type: str,
    info_payload: dict[str, Any],
    metadata_encoding: str,
    metadata_must_be_string: bool,
) -> KeetaSetInfoAccountInfoCandidateV1:
    findings: list[KeetaSetInfoAccountInfoValidationFindingV1] = []
    valid = True
    for field in ("name", "description"):
        if not isinstance(info_payload.get(field), str) or not str(info_payload.get(field)).strip():
            valid = False
            findings.append(
                _finding(
                    f"{candidate_id}_{field}_invalid",
                    "ERROR",
                    f"Candidate field `{field}` must be a non-empty string.",
                )
            )

    metadata_value = info_payload.get("metadata")
    if metadata_must_be_string and not isinstance(metadata_value, str):
        valid = False
        findings.append(
            _finding(
                f"{candidate_id}_metadata_not_string",
                "ERROR",
                "metadata must be a string according to local SDK declaration evidence.",
            )
        )
    elif not metadata_must_be_string and metadata_value is None:
        valid = False
        findings.append(
            _finding(
                f"{candidate_id}_metadata_missing",
                "ERROR",
                "metadata field is missing.",
            )
        )
    else:
        findings.append(
            _finding(
                f"{candidate_id}_metadata_present",
                "INFO",
                "metadata field is present.",
                {"metadata_type": type(metadata_value).__name__},
            )
        )

    return KeetaSetInfoAccountInfoCandidateV1(
        candidate_id=candidate_id,
        candidate_type=candidate_type,  # type: ignore[arg-type]
        info_payload=info_payload,
        metadata_encoding=metadata_encoding,  # type: ignore[arg-type]
        local_validation_passed=valid,
        findings=findings,
    )


def build_keeta_set_info_account_info_fixture(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    generated_at: datetime | None = None,
) -> KeetaSetInfoAccountInfoFixtureV1:
    ts = (generated_at or payload.generated_at).astimezone(UTC).replace(microsecond=0)
    call_shape = discover_keeta_set_info_call_shape(generated_at=ts)
    metadata_reference_obj = _metadata_reference_from_anchor_payload(payload)
    metadata_reference_string = _canonical_json_text(metadata_reference_obj)
    metadata_must_be_string, metadata_type_findings, unknowns = _metadata_must_be_string_by_declaration()
    findings = list(metadata_type_findings)

    candidates: list[KeetaSetInfoAccountInfoCandidateV1] = [
        _candidate(
            candidate_id="candidate_metadata_string",
            candidate_type="METADATA_STRING",
            info_payload={
                "name": DEFAULT_NAME,
                "description": DEFAULT_DESCRIPTION,
                "metadata": metadata_reference_string,
            },
            metadata_encoding="STRING_CANONICAL_JSON",
            metadata_must_be_string=metadata_must_be_string,
        ),
        _candidate(
            candidate_id="candidate_metadata_object",
            candidate_type="METADATA_OBJECT",
            info_payload={
                "name": DEFAULT_NAME,
                "description": DEFAULT_DESCRIPTION,
                "metadata": metadata_reference_obj,
            },
            metadata_encoding="OBJECT_JSON",
            metadata_must_be_string=metadata_must_be_string,
        ),
        _candidate(
            candidate_id="candidate_minimal_required",
            candidate_type="MINIMAL_REQUIRED_FIELDS",
            info_payload={
                "name": DEFAULT_NAME,
                "description": DEFAULT_DESCRIPTION,
                "metadata": payload.metadata_hash,
            },
            metadata_encoding="STRING_HASH_ONLY",
            metadata_must_be_string=metadata_must_be_string,
        ),
    ]

    typecheck_performed, typecheck_output, typecheck_error = _run_local_typescript_fixture_check(candidates)
    if typecheck_performed and typecheck_output:
        findings.append(
            _finding(
                "typescript_local_checker_ran",
                "INFO",
                "Local TypeScript checker ran successfully against fixture candidates.",
                {
                    "schema_version": typecheck_output.get("schema_version"),
                    "status": typecheck_output.get("status"),
                },
            )
        )
        per_candidate = {row.get("candidate_id"): row for row in typecheck_output.get("candidates", [])}
        updated_candidates: list[KeetaSetInfoAccountInfoCandidateV1] = []
        for candidate in candidates:
            evidence = per_candidate.get(candidate.candidate_id, {})
            compile_ok = bool(evidence.get("compile_time_assignable_by_string_shape_rule"))
            updated_candidates.append(
                candidate.model_copy(
                    update={
                        "typescript_compile_evidence": compile_ok,
                        "findings": [
                            *candidate.findings,
                            _finding(
                                f"{candidate.candidate_id}_typescript_evidence",
                                "INFO" if compile_ok else "WARNING",
                                "TypeScript local checker evidence attached.",
                                {"evidence": evidence},
                            ),
                        ],
                    }
                )
            )
        candidates = updated_candidates
    else:
        findings.append(
            _finding(
                "typescript_local_checker_skipped_or_failed",
                "WARNING",
                "Local TypeScript checker was unavailable or failed; keeping declaration-only evidence.",
                {"error": typecheck_error},
            )
        )
        unknowns.append("No executable local TypeScript checker evidence for candidate assignability.")

    candidate_by_type = {candidate.candidate_type: candidate for candidate in candidates}
    string_candidate = candidate_by_type.get("METADATA_STRING")
    object_candidate = candidate_by_type.get("METADATA_OBJECT")
    string_valid = bool(string_candidate and string_candidate.local_validation_passed)
    object_valid = bool(object_candidate and object_candidate.local_validation_passed)
    any_valid = any(candidate.local_validation_passed for candidate in candidates)
    ts_evidence = any(candidate.typescript_compile_evidence for candidate in candidates)

    errors: list[str] = []
    warnings: list[str] = []
    if not any_valid:
        errors.append("No valid AccountInfoWithoutAccount candidate was produced.")
    if not string_valid:
        errors.append("METADATA_STRING candidate must be valid for conservative fallback path.")
    if call_shape.status.status == "PARTIALLY_VERIFIED":
        unknowns.extend(call_shape.unknowns)
        warnings.append("Krok 50 call shape remains partially verified; fixture readiness is partial.")
    elif call_shape.status.status not in {"VERIFIED", "PARTIALLY_VERIFIED"}:
        warnings.append(f"Krok 50 call shape status is {call_shape.status.status}.")

    unknowns = list(dict.fromkeys(unknowns))
    warnings = list(dict.fromkeys(warnings))

    if call_shape.status.status == "PLACEHOLDER_ONLY":
        status_value = "PLACEHOLDER_ONLY"
    elif errors:
        status_value = "INVALID_CANDIDATE"
    elif unknowns:
        status_value = "PARTIALLY_READY" if any_valid else "BLOCKED_BY_UNKNOWN_SHAPE"
    elif ts_evidence and string_valid:
        status_value = "FIXTURE_READY"
    else:
        status_value = "PARTIALLY_READY"

    ready_for_future_explicit_submit_test = status_value == "FIXTURE_READY"
    status = KeetaSetInfoAccountInfoFixtureStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=status_value in {"FIXTURE_READY", "PARTIALLY_READY"},
        metadata_string_candidate_present=string_candidate is not None,
        metadata_string_candidate_valid=string_valid,
        object_candidate_present=object_candidate is not None,
        object_candidate_valid=object_valid,
        local_typescript_typecheck_performed=typecheck_performed,
        ready_for_future_explicit_submit_test=ready_for_future_explicit_submit_test,
        errors=errors,
        warnings=warnings,
        unknowns=unknowns,
    )

    fixture = KeetaSetInfoAccountInfoFixtureV1(
        generated_at=ts,
        source_payload_schema_version=payload.schema_version,
        source_payload_hash=canonical_json_hash(payload.model_dump(mode="json")),
        source_metadata_hash=payload.metadata_hash,
        call_shape_status=call_shape.status.status,
        call_shape_hash=call_shape.call_shape_hash,
        metadata_must_be_string_by_local_evidence=metadata_must_be_string,
        candidates=candidates,
        findings=findings,
        unknowns=unknowns,
        status=status,
        fixture_hash="sha256:pending",
    )
    fixture.fixture_hash = _compute_fixture_hash(fixture)
    return fixture


def validate_keeta_set_info_account_info_fixture(
    *,
    fixture: KeetaSetInfoAccountInfoFixtureV1,
) -> KeetaSetInfoAccountInfoFixtureStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    if not fixture.no_submit_performed:
        errors.append("no_submit_performed must be true")
    if not fixture.no_network_call_performed:
        errors.append("no_network_call_performed must be true")
    if not fixture.no_blockchain_write_performed:
        errors.append("no_blockchain_write_performed must be true")
    if not fixture.no_private_key_handling:
        errors.append("no_private_key_handling must be true")

    has_string_candidate = any(candidate.candidate_type == "METADATA_STRING" for candidate in fixture.candidates)
    if not has_string_candidate:
        errors.append("fixture must include METADATA_STRING candidate")

    if _contains_secret_marker(fixture.model_dump(mode="json")):
        errors.append("fixture appears to contain secret-like markers")

    expected_hash = _compute_fixture_hash(fixture)
    if fixture.fixture_hash != expected_hash:
        errors.append("fixture_hash mismatch")

    if fixture.status.status == "FIXTURE_READY" and not fixture.status.local_typescript_typecheck_performed:
        errors.append("FIXTURE_READY requires local TypeScript typecheck evidence.")

    return KeetaSetInfoAccountInfoFixtureStatusV1(
        status=fixture.status.status,
        valid=(len(errors) == 0 and fixture.status.status in {"FIXTURE_READY", "PARTIALLY_READY"}),
        metadata_string_candidate_present=has_string_candidate,
        metadata_string_candidate_valid=fixture.status.metadata_string_candidate_valid,
        object_candidate_present=fixture.status.object_candidate_present,
        object_candidate_valid=fixture.status.object_candidate_valid,
        local_typescript_typecheck_performed=fixture.status.local_typescript_typecheck_performed,
        ready_for_future_explicit_submit_test=fixture.status.ready_for_future_explicit_submit_test,
        errors=errors,
        warnings=list(dict.fromkeys([*fixture.status.warnings, *warnings])),
        unknowns=fixture.status.unknowns,
    )


def build_keeta_set_info_account_info_fixture_manifest(
    *,
    fixture: KeetaSetInfoAccountInfoFixtureV1,
    validation: KeetaSetInfoAccountInfoFixtureStatusV1,
    fixture_path: Path = DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoAccountInfoFixtureManifestV1:
    ts = (generated_at or fixture.generated_at).astimezone(UTC).replace(microsecond=0)
    fixture_size_bytes = _size_bytes(fixture.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_set_info_account_info_fixture_manifest.v1",
        "fixture_path": str(fixture_path),
        "fixture_hash": fixture.fixture_hash,
        "fixture_size_bytes": fixture_size_bytes,
        "status": validation.status,
        "ready_for_future_explicit_submit_test": validation.ready_for_future_explicit_submit_test,
    }
    return KeetaSetInfoAccountInfoFixtureManifestV1(
        generated_at=ts,
        fixture_path=str(fixture_path),
        fixture_hash=fixture.fixture_hash,
        fixture_size_bytes=fixture_size_bytes,
        status=validation.status,
        ready_for_future_explicit_submit_test=validation.ready_for_future_explicit_submit_test,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_set_info_account_info_fixture(
    *,
    fixture: KeetaSetInfoAccountInfoFixtureV1,
    fixture_path: Path = DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoAccountInfoFixtureBuildResultV1:
    validation = validate_keeta_set_info_account_info_fixture(fixture=fixture)
    manifest = build_keeta_set_info_account_info_fixture_manifest(
        fixture=fixture,
        validation=validation,
        fixture_path=fixture_path,
        generated_at=generated_at,
    )

    fixture_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    fixture_path.write_text(
        json.dumps(fixture.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaSetInfoAccountInfoFixtureBuildResultV1(
        fixture=fixture,
        validation=validation,
        manifest=manifest,
    )
