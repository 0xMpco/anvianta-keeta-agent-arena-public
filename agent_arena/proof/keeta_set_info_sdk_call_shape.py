from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_sdk_call_shape_v1 import (
    KeetaSetInfoSdkCallShapeBuildResultV1,
    KeetaSetInfoSdkCallShapeFindingV1,
    KeetaSetInfoSdkCallShapeManifestV1,
    KeetaSetInfoSdkCallShapeStatusV1,
    KeetaSetInfoSdkCallShapeV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.keeta.sdk_bridge import INTROSPECTION_JSON_PATH, validate_keeta_sdk_introspection_artifact


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH = (
    ROOT / "artifacts" / "keeta_set_info_sdk_call_shape" / "keeta_set_info_sdk_call_shape.json"
)
DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_set_info_sdk_call_shape" / "keeta_set_info_sdk_call_shape_manifest.json"
)
SDK_INDEX_D_TS_PATH = ROOT / "keeta_bridge" / "node_modules" / "@keetanetwork" / "keetanet-client" / "client" / "index.d.ts"
SDK_INDEX_BROWSER_D_TS_PATH = (
    ROOT / "keeta_bridge" / "node_modules" / "@keetanetwork" / "keetanet-client" / "client" / "index-browser.d.ts"
)
SDK_LEDGER_TYPES_D_TS_PATH = (
    ROOT / "keeta_bridge" / "node_modules" / "@keetanetwork" / "keetanet-client" / "lib" / "ledger" / "types.d.ts"
)
SDK_SUBMIT_BRIDGE_PATH = ROOT / "keeta_bridge" / "src" / "submit_anchor.ts"
SUBMIT_PLAN_ARTIFACT_PATH = ROOT / "artifacts" / "keeta_set_info_submit_planner" / "keeta_set_info_submit_plan.json"
SCHEMA_VERSION = "agent_arena.keeta_set_info_sdk_call_shape.v1"


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_call_shape_hash(call_shape: KeetaSetInfoSdkCallShapeV1) -> str:
    material = call_shape.model_dump(mode="json")
    material["call_shape_hash"] = None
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
    source: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> KeetaSetInfoSdkCallShapeFindingV1:
    return KeetaSetInfoSdkCallShapeFindingV1(
        finding_id=finding_id,
        severity=severity,  # type: ignore[arg-type]
        source=source,
        message=message,
        details=details or {},
    )


def _extract_set_info_signature(text: str) -> str | None:
    match = re.search(r"setInfo\(\s*info:\s*([^)]+)\)\s*:\s*Promise<", text, flags=re.MULTILINE)
    if not match:
        return None
    return f"setInfo(info: {match.group(1).strip()}): Promise<...>"


def _discover_set_info_method_like_krok49() -> dict[str, Any]:
    artifact_path = Path(INTROSPECTION_JSON_PATH)
    if artifact_path.exists():
        try:
            payload = json.loads(artifact_path.read_text(encoding="utf-8"))
            validated = validate_keeta_sdk_introspection_artifact(payload)
            supports = bool(validated.get("supports_metadata_set_info"))
            method = validated.get("generic_anchor_method_selected")
            return {
                "source": "runtime_keeta_sdk_introspection_v1",
                "artifact_path": str(artifact_path),
                "supports_metadata_set_info": supports,
                "supports_generic_anchor_method": bool(validated.get("supports_generic_anchor_method")),
                "sdk_version": validated.get("sdk_version"),
                "method": method,
                "method_available": supports and isinstance(method, str) and "setinfo" in method.lower(),
            }
        except Exception as exc:  # pragma: no cover - defensive path
            return {
                "source": "runtime_keeta_sdk_introspection_v1",
                "artifact_path": str(artifact_path),
                "method_available": False,
                "error": f"introspection artifact parse failed: {exc}",
            }

    source_files = [
        ROOT / "keeta_bridge" / "src" / "introspect_sdk.ts",
        ROOT / "keeta_bridge" / "src" / "submit_anchor.ts",
    ]
    set_info_markers: dict[str, bool] = {}
    for source in source_files:
        if source.exists():
            text = source.read_text(encoding="utf-8")
            set_info_markers[str(source)] = "setInfo" in text
        else:
            set_info_markers[str(source)] = False
    likely_present = any(set_info_markers.values())
    return {
        "source": "bridge_source_scan_only",
        "artifact_path": str(artifact_path),
        "method_available": False,
        "method": "UserClient.setInfo(metadata)" if likely_present else None,
        "supports_metadata_set_info": likely_present,
        "bridge_source_markers": set_info_markers,
        "warning": "Runtime SDK introspection artifact unavailable; method not runtime-resolved.",
    }


def _extract_user_client_options_block(text: str) -> dict[str, str]:
    block = re.search(r"interface\s+UserClientOptions\s*\{(?P<body>.*?)\n\}", text, flags=re.DOTALL)
    if not block:
        return {}
    body = block.group("body")
    fields: dict[str, str] = {}
    for field_match in re.finditer(r"\n\s*([A-Za-z0-9_]+)\??:\s*([^;]+);", body):
        field = field_match.group(1).strip()
        type_str = re.sub(r"\s+", " ", field_match.group(2).strip())
        fields[field] = type_str
    return fields


def _extract_account_info_shape(types_text: str) -> tuple[dict[str, Any], list[str]]:
    unknowns: list[str] = []
    alias_match = re.search(
        r"type\s+AccountInfoWithoutAccount\s*=\s*([^;]+);",
        types_text,
        flags=re.MULTILINE,
    )
    alias = alias_match.group(1).strip() if alias_match else None
    if alias is None:
        unknowns.append("AccountInfoWithoutAccount alias was not found in SDK ledger types declaration.")
        alias = "UNKNOWN"

    required_fields = []
    optional_fields = []
    for field in ("name", "description", "metadata"):
        if re.search(rf"\n\s*{field}:\s*string;", types_text):
            required_fields.append(field)
        else:
            unknowns.append(f"Expected `{field}: string` field was not found in BaseAccountInfo declaration.")

    if re.search(r"\n\s*defaultPermission\?:\s*Permissions;", types_text):
        optional_fields.append("defaultPermission?: Permissions")
    if re.search(r"\n\s*supply:\s*bigint;", types_text):
        optional_fields.append("supply: bigint (token account variant)")
    if re.search(r"\n\s*multisigQuorum:\s*bigint\s*\|\s*null;", types_text):
        optional_fields.append("multisigQuorum: bigint | null (multisig account variant)")

    shape = {
        "info_type_alias": alias,
        "required_fields_observed": required_fields,
        "conditional_fields_observed": optional_fields,
    }
    if alias == "DistributiveOmit<AccountInfo, 'account'>":
        unknowns.append(
            "Without `account` discriminant in argument type, account-variant-specific requiredness cannot be fully proven offline."
        )
    return shape, unknowns


def _load_introspection_findings(findings: list[KeetaSetInfoSdkCallShapeFindingV1]) -> tuple[dict[str, Any], bool, list[str]]:
    discoverable_in: list[str] = []
    method_discoverable = False
    introspection_meta: dict[str, Any] = {}

    path = Path(INTROSPECTION_JSON_PATH)
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            validated = validate_keeta_sdk_introspection_artifact(payload)
            introspection_meta = {
                "status": validated.get("status"),
                "sdk_package": validated.get("sdk_package"),
                "sdk_version": validated.get("sdk_version"),
                "supports_metadata_set_info": bool(validated.get("supports_metadata_set_info")),
                "generic_anchor_method_selected": validated.get("generic_anchor_method_selected"),
                "artifact_path": str(path),
            }
            if bool(validated.get("supports_metadata_set_info")):
                method_discoverable = True
                discoverable_in.append("runtime_keeta_sdk_introspection_v1")
            findings.append(
                _finding(
                    "introspection_artifact_loaded",
                    "INFO",
                    str(path),
                    "Loaded runtime SDK introspection artifact for method discovery.",
                    introspection_meta,
                )
            )
        except Exception as exc:  # pragma: no cover - defensive path
            findings.append(
                _finding(
                    "introspection_artifact_invalid",
                    "WARNING",
                    str(path),
                    f"Failed to parse/validate runtime SDK introspection artifact: {exc}",
                )
            )
    else:
        findings.append(
            _finding(
                "introspection_artifact_missing",
                "WARNING",
                str(path),
                "Runtime SDK introspection artifact is missing; using declaration/source evidence only.",
            )
        )

    sandbox_discovery = _discover_set_info_method_like_krok49()
    if sandbox_discovery.get("method_available"):
        method_discoverable = True
        discoverable_in.append("krok49_sandbox_discovery_helper")
    findings.append(
        _finding(
            "krok49_discovery_helper",
            "INFO",
            "agent_arena.proof.keeta_set_info_sdk_call_shape._discover_set_info_method_like_krok49",
            "Krok 49-equivalent local discovery helper evaluated for additive consistency.",
            {
                "source": sandbox_discovery.get("source"),
                "method_available": bool(sandbox_discovery.get("method_available")),
                "method": sandbox_discovery.get("method"),
            },
        )
    )
    return introspection_meta, method_discoverable, sorted(set(discoverable_in))


def discover_keeta_set_info_call_shape(*, generated_at: datetime | None = None) -> KeetaSetInfoSdkCallShapeV1:
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    findings: list[KeetaSetInfoSdkCallShapeFindingV1] = []
    errors: list[str] = []
    warnings: list[str] = []
    unknowns: list[str] = []
    discoverable_in: list[str] = []
    method_discoverable = False
    callable_name: str | None = None
    callable_path: str | None = None
    payload_field: str | None = None
    method_signature_excerpt: str | None = None
    expected_argument_shape: dict[str, Any] = {}
    argument_shape_known = False
    argument_shape_ambiguous = False

    introspection_meta, method_from_introspection, sources = _load_introspection_findings(findings)
    method_discoverable = method_discoverable or method_from_introspection
    discoverable_in.extend(sources)

    signature_candidates: dict[str, str] = {}
    for label, path in (
        ("sdk_index_d_ts", SDK_INDEX_D_TS_PATH),
        ("sdk_index_browser_d_ts", SDK_INDEX_BROWSER_D_TS_PATH),
    ):
        if not path.exists():
            warnings.append(f"SDK declaration file missing: {path}")
            findings.append(
                _finding(
                    f"{label}_missing",
                    "WARNING",
                    str(path),
                    "SDK declaration file missing; signature extraction skipped.",
                )
            )
            continue
        text = path.read_text(encoding="utf-8")
        signature = _extract_set_info_signature(text)
        if signature:
            signature_candidates[label] = signature
            method_discoverable = True
            discoverable_in.append(label)
            findings.append(
                _finding(
                    f"{label}_set_info_signature",
                    "INFO",
                    str(path),
                    "Found UserClient.setInfo signature in SDK declaration file.",
                    {"signature": signature},
                )
            )
        else:
            warnings.append(f"setInfo signature not found in {path}")
            findings.append(
                _finding(
                    f"{label}_set_info_missing",
                    "WARNING",
                    str(path),
                    "No UserClient.setInfo signature found in SDK declaration file.",
                )
            )

    unique_signatures = sorted(set(signature_candidates.values()))
    if len(unique_signatures) > 1:
        argument_shape_ambiguous = True
        unknowns.append("Multiple distinct setInfo signatures found across SDK declaration targets.")
        warnings.append("setInfo signature is ambiguous across declaration files")
    elif len(unique_signatures) == 1:
        method_signature_excerpt = unique_signatures[0]
        callable_name = "UserClient.setInfo"
        callable_path = "@keetanetwork/keetanet-client/client/index.d.ts#UserClient.setInfo"

    if SDK_LEDGER_TYPES_D_TS_PATH.exists():
        types_text = SDK_LEDGER_TYPES_D_TS_PATH.read_text(encoding="utf-8")
        shape, type_unknowns = _extract_account_info_shape(types_text)
        expected_argument_shape.update(shape)
        unknowns.extend(type_unknowns)
        if shape.get("required_fields_observed"):
            argument_shape_known = True
            payload_field = "metadata"
            discoverable_in.append("sdk_ledger_types_d_ts")
            findings.append(
                _finding(
                    "account_info_shape_extracted",
                    "INFO",
                    str(SDK_LEDGER_TYPES_D_TS_PATH),
                    "Extracted AccountInfoWithoutAccount composition from SDK type declarations.",
                    shape,
                )
            )
    else:
        warnings.append(f"SDK ledger types declaration missing: {SDK_LEDGER_TYPES_D_TS_PATH}")
        unknowns.append("Unable to inspect AccountInfoWithoutAccount because SDK ledger types declaration file is missing.")

    # Confirm that bridge usage includes metadata payload field in setInfo example call.
    if SDK_SUBMIT_BRIDGE_PATH.exists():
        submit_source = SDK_SUBMIT_BRIDGE_PATH.read_text(encoding="utf-8")
        if "client.setInfo({" in submit_source and "metadata" in submit_source:
            discoverable_in.append("keeta_bridge_submit_anchor_source")
            findings.append(
                _finding(
                    "bridge_set_info_usage_example",
                    "INFO",
                    str(SDK_SUBMIT_BRIDGE_PATH),
                    "Bridge source includes a metadata-bearing setInfo call example.",
                    {"payload_field_observed": "metadata"},
                )
            )
            if payload_field is None:
                payload_field = "metadata"
        else:
            warnings.append("Bridge submit source did not provide a clear metadata setInfo usage example.")
    else:
        warnings.append(f"Bridge submit source missing: {SDK_SUBMIT_BRIDGE_PATH}")

    placeholder_only_signal = False
    if SUBMIT_PLAN_ARTIFACT_PATH.exists():
        try:
            plan = json.loads(SUBMIT_PLAN_ARTIFACT_PATH.read_text(encoding="utf-8"))
            future_sdk_method = str(plan.get("preview", {}).get("future_sdk_method", ""))
            if "[PLACEHOLDER]" in future_sdk_method:
                placeholder_only_signal = True
                findings.append(
                    _finding(
                        "planner_placeholder_signal",
                        "INFO",
                        str(SUBMIT_PLAN_ARTIFACT_PATH),
                        "Planner still carries placeholder signal for future SDK method.",
                        {"future_sdk_method": future_sdk_method},
                    )
                )
        except Exception:
            pass

    discoverable_in = sorted(set(discoverable_in))
    unknowns = list(dict.fromkeys(unknowns))
    warnings = list(dict.fromkeys(warnings))

    if errors:
        status_value = "BLOCKED"
    elif not method_discoverable:
        status_value = "NOT_FOUND"
    elif argument_shape_ambiguous:
        status_value = "AMBIGUOUS"
    elif placeholder_only_signal and not argument_shape_known:
        status_value = "PLACEHOLDER_ONLY"
    elif method_discoverable and argument_shape_known and not unknowns:
        status_value = "VERIFIED"
    else:
        status_value = "PARTIALLY_VERIFIED"

    ready_for_future_explicit_submit_test = status_value == "VERIFIED"
    if status_value == "PARTIALLY_VERIFIED":
        warnings.append("Call shape is only partially verified; unresolved unknowns remain.")

    status = KeetaSetInfoSdkCallShapeStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(status_value in {"VERIFIED", "PARTIALLY_VERIFIED"}),
        method_discoverable=method_discoverable,
        argument_shape_known=argument_shape_known,
        argument_shape_ambiguous=argument_shape_ambiguous,
        ready_for_future_explicit_submit_test=ready_for_future_explicit_submit_test,
        errors=errors,
        warnings=warnings,
        unknowns=unknowns,
    )

    call_shape = KeetaSetInfoSdkCallShapeV1(
        generated_at=ts,
        method_discoverable=method_discoverable,
        discoverable_in=discoverable_in,
        callable_name=callable_name,
        callable_path=callable_path,
        payload_field=payload_field,
        expected_argument_shape=expected_argument_shape,
        method_signature_excerpt=method_signature_excerpt,
        future_call_preview_metadata_only={
            "non_executable": True,
            "callable": callable_name or "UserClient.setInfo",
            "arguments_preview": {
                "name": "ANVIANTA",
                "description": "Account metadata anchor reference description",
                "metadata": "base64(JSON(anchor_reference))",
            },
            "options_preview": {
                "usePublishAid": "optional boolean",
                "publishAidURL": "optional string",
                "account": "optional GenericAccount",
                "generateFeeBlock": "optional callback",
            },
            "source_evidence": {
                "introspection": introspection_meta,
                "signature_candidates": signature_candidates,
            },
        },
        findings=findings,
        unknowns=unknowns,
        status=status,
        call_shape_hash="sha256:pending",
    )
    call_shape.call_shape_hash = _compute_call_shape_hash(call_shape)
    return call_shape


def validate_keeta_set_info_call_shape(*, call_shape: KeetaSetInfoSdkCallShapeV1) -> KeetaSetInfoSdkCallShapeStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    if not call_shape.no_submit_performed:
        errors.append("no_submit_performed must be true")
    if not call_shape.no_network_call_performed:
        errors.append("no_network_call_performed must be true")
    if not call_shape.no_blockchain_write_performed:
        errors.append("no_blockchain_write_performed must be true")
    if not call_shape.no_private_key_handling:
        errors.append("no_private_key_handling must be true")

    if call_shape.method_discoverable and not call_shape.callable_name:
        warnings.append("Method discoverable but callable_name is missing.")
    if call_shape.method_discoverable and not call_shape.method_signature_excerpt:
        warnings.append("Method discoverable but method_signature_excerpt is missing.")
    if call_shape.payload_field != "metadata":
        warnings.append("payload_field is expected to be metadata for setInfo anchor path.")

    if _contains_secret_marker(call_shape.model_dump(mode="json")):
        errors.append("call shape artifact contains forbidden secret-like marker")

    expected_hash = _compute_call_shape_hash(call_shape)
    if call_shape.call_shape_hash != expected_hash:
        errors.append("call_shape_hash mismatch")

    current_status = call_shape.status.status
    valid = len(errors) == 0 and current_status in {"VERIFIED", "PARTIALLY_VERIFIED"}
    return KeetaSetInfoSdkCallShapeStatusV1(
        status=current_status,
        valid=valid,
        method_discoverable=call_shape.status.method_discoverable,
        argument_shape_known=call_shape.status.argument_shape_known,
        argument_shape_ambiguous=call_shape.status.argument_shape_ambiguous,
        ready_for_future_explicit_submit_test=call_shape.status.ready_for_future_explicit_submit_test,
        errors=errors,
        warnings=list(dict.fromkeys([*call_shape.status.warnings, *warnings])),
        unknowns=call_shape.unknowns,
    )


def build_keeta_set_info_call_shape_manifest(
    *,
    call_shape: KeetaSetInfoSdkCallShapeV1,
    validation: KeetaSetInfoSdkCallShapeStatusV1,
    call_shape_path: Path = DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSdkCallShapeManifestV1:
    ts = (generated_at or call_shape.generated_at).astimezone(UTC).replace(microsecond=0)
    call_shape_size_bytes = _size_bytes(call_shape.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_set_info_sdk_call_shape_manifest.v1",
        "call_shape_path": str(call_shape_path),
        "call_shape_hash": call_shape.call_shape_hash,
        "call_shape_size_bytes": call_shape_size_bytes,
        "status": validation.status,
        "method_discoverable": validation.method_discoverable,
        "ready_for_future_explicit_submit_test": validation.ready_for_future_explicit_submit_test,
    }
    return KeetaSetInfoSdkCallShapeManifestV1(
        generated_at=ts,
        call_shape_path=str(call_shape_path),
        call_shape_hash=call_shape.call_shape_hash,
        call_shape_size_bytes=call_shape_size_bytes,
        status=validation.status,
        method_discoverable=validation.method_discoverable,
        ready_for_future_explicit_submit_test=validation.ready_for_future_explicit_submit_test,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_set_info_call_shape(
    *,
    call_shape: KeetaSetInfoSdkCallShapeV1,
    call_shape_path: Path = DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSdkCallShapeBuildResultV1:
    if _contains_secret_marker(call_shape.model_dump(mode="json")):
        raise RuntimeError("Refusing to export call shape artifact: secret-like marker detected.")

    validation = validate_keeta_set_info_call_shape(call_shape=call_shape)
    manifest = build_keeta_set_info_call_shape_manifest(
        call_shape=call_shape,
        validation=validation,
        call_shape_path=call_shape_path,
        generated_at=generated_at,
    )

    call_shape_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    call_shape_path.write_text(
        json.dumps(call_shape.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaSetInfoSdkCallShapeBuildResultV1(
        call_shape=call_shape,
        validation=validation,
        manifest=manifest,
    )
