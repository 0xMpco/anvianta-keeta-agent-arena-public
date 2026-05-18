from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_account_info_fixture_v1 import KeetaSetInfoAccountInfoFixtureV1
from agent_arena.contracts.keeta_set_info_sdk_call_shape_v1 import KeetaSetInfoSdkCallShapeV1
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_runbook_v1 import (
    KeetaTestnetSubmitEvidenceChecklistV1,
    KeetaTestnetSubmitPreflightCheckV1,
    KeetaTestnetSubmitRunbookBuildResultV1,
    KeetaTestnetSubmitRunbookManifestV1,
    KeetaTestnetSubmitRunbookStepV1,
    KeetaTestnetSubmitRunbookV1,
    KeetaTestnetSubmitStopConditionV1,
)
from agent_arena.contracts.keeta_testnet_submit_sandbox_v1 import KeetaTestnetSubmitSandboxResultV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_account_info_fixture import DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH
from agent_arena.proof.keeta_set_info_sdk_call_shape import DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH
from agent_arena.proof.keeta_testnet_submit_payload_wiring import DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH
from agent_arena.proof.keeta_testnet_submit_sandbox import (
    DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH,
    ENV_CONFIRM,
    ENV_NETWORK,
    ENV_SUBMIT_ENABLED,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_runbook" / "keeta_testnet_submit_runbook.json"
)
DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_runbook" / "keeta_testnet_submit_runbook_manifest.json"
)
DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_MARKDOWN_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_runbook" / "keeta_testnet_submit_runbook.md"
)
DRY_RUN_COMMAND = "bin/agent-arena-run-keeta-testnet-submit-sandbox-demo"
EXPLICIT_SUBMIT_COMMAND_TEMPLATE = (
    "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED=<manual_gate_true> "
    "ANVIANTA_KEETA_TESTNET_NETWORK=<manual_gate_testnet> "
    "ANVIANTA_KEETA_SET_INFO_CONFIRM=<manual_confirmation_marker> "
    "bin/agent-arena-run-keeta-testnet-submit-sandbox-demo --attempt-submit"
)
FORBIDDEN_SECRET_MARKERS = (
    "anvianta_keeta_seed=",
    "\"private_key\":",
    "\"secret_key\":",
    "\"wallet_seed\":",
    "\"mnemonic\":",
    "\"passphrase\":",
    "-----begin private key-----",
)
FORBIDDEN_ENV_VALUE_MARKERS = (
    "anvianta_keeta_testnet_submit_enabled=true",
    "anvianta_keeta_testnet_network=testnet",
    "i_understand_this_writes_to_testnet",
)


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _contains_forbidden_marker(obj: Any, markers: tuple[str, ...]) -> bool:
    markers_lower = tuple(marker.lower() for marker in markers)

    def _walk(value: Any) -> bool:
        if isinstance(value, str):
            text = value.lower()
            return any(marker in text for marker in markers_lower)
        if isinstance(value, dict):
            return any(_walk(item) for item in value.values())
        if isinstance(value, list):
            return any(_walk(item) for item in value)
        return False

    return _walk(obj)


def _compute_runbook_hash(runbook: KeetaTestnetSubmitRunbookV1) -> str:
    material = runbook.model_dump(mode="json")
    material["runbook_hash"] = None
    return canonical_json_hash(material)


def _check(
    check_id: str,
    description: str,
    evidence_required: str,
    *,
    status: str = "PENDING_MANUAL",
) -> KeetaTestnetSubmitPreflightCheckV1:
    return KeetaTestnetSubmitPreflightCheckV1(
        check_id=check_id,
        description=description,
        evidence_required=evidence_required,
        status=status,  # type: ignore[arg-type]
    )


def _default_run_is_safe(sandbox_result: KeetaTestnetSubmitSandboxResultV1) -> bool:
    return (
        sandbox_result.status.status == "DRY_RUN_ONLY"
        or (
            not sandbox_result.status.submit_attempted
            and sandbox_result.receipt.tx_hash is None
            and sandbox_result.no_automatic_submit
            and sandbox_result.no_private_key_stored
        )
    )


def build_keeta_testnet_submit_runbook(
    *,
    sdk_call_shape: KeetaSetInfoSdkCallShapeV1,
    account_info_fixture: KeetaSetInfoAccountInfoFixtureV1,
    payload_wiring: KeetaTestnetSubmitPayloadWiringV1,
    sandbox_result: KeetaTestnetSubmitSandboxResultV1,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitRunbookV1:
    ts = (generated_at or payload_wiring.generated_at).astimezone(UTC).replace(microsecond=0)
    metadata_string_candidate = next(
        (
            candidate
            for candidate in account_info_fixture.candidates
            if candidate.candidate_type == "METADATA_STRING"
        ),
        None,
    )
    if metadata_string_candidate is None:
        raise RuntimeError("METADATA_STRING candidate is required for Keeta testnet submit runbook v1.")

    selected_candidate_id = metadata_string_candidate.candidate_id
    selected_info_payload = metadata_string_candidate.info_payload
    required_env_gate_names = [ENV_SUBMIT_ENABLED, ENV_NETWORK, ENV_CONFIRM]

    current_status = {
        "summary": "Krok 49/50/51/52 artifacts captured; manual dry-run-first submit governance prepared.",
        "krok_49_sandbox": {
            "schema_version": sandbox_result.schema_version,
            "status": sandbox_result.status.status,
            "mode": sandbox_result.mode,
            "sandbox_hash": sandbox_result.sandbox_hash,
            "submit_attempted": sandbox_result.status.submit_attempted,
            "dry_run_only": sandbox_result.status.dry_run_only,
        },
        "krok_50_sdk_call_shape": {
            "schema_version": sdk_call_shape.schema_version,
            "status": sdk_call_shape.status.status,
            "call_shape_hash": sdk_call_shape.call_shape_hash,
            "method_discoverable": sdk_call_shape.status.method_discoverable,
            "callable_name": sdk_call_shape.callable_name,
        },
        "krok_51_account_info_fixture": {
            "schema_version": account_info_fixture.schema_version,
            "status": account_info_fixture.status.status,
            "fixture_hash": account_info_fixture.fixture_hash,
            "local_typescript_typecheck_performed": account_info_fixture.status.local_typescript_typecheck_performed,
        },
        "krok_52_payload_wiring": {
            "schema_version": payload_wiring.schema_version,
            "status": payload_wiring.status.status,
            "wiring_hash": payload_wiring.wiring_hash,
            "selected_candidate_type": payload_wiring.selected_candidate_type,
            "selected_candidate_id": payload_wiring.selected_candidate_id,
            "method": payload_wiring.method,
        },
    }

    required_local_artifacts = [
        str(DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH),
        str(DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH),
        str(DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH),
        str(DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH),
    ]

    required_manual_checks = [
        _check(
            "sandbox_dry_run_only_confirmed",
            "Confirm Krok 49 default run is safe: DRY_RUN_ONLY is expected, and any non-dry status must still show no submit attempt/tx hash/private-key handling.",
            "Capture sandbox status, submit_attempted flag, tx_hash, and sandbox_hash from the local artifact.",
            status="SATISFIED_FROM_ARTIFACT" if _default_run_is_safe(sandbox_result) else "FAILED_FROM_ARTIFACT",
        ),
        _check(
            "env_gate_names_confirmed",
            "Confirm all required env gate names are known before any submit attempt.",
            f"Record gate names exactly: {', '.join(required_env_gate_names)}.",
        ),
        _check(
            "payload_candidate_confirmed",
            "Confirm selected candidate type for first submit attempt is METADATA_STRING.",
            f"Record candidate_id {selected_candidate_id} and candidate_type METADATA_STRING.",
            status="SATISFIED_FROM_ARTIFACT",
        ),
        _check(
            "sdk_method_confirmed",
            "Confirm expected SDK method is UserClient.setInfo and payload field is metadata string.",
            "Capture callable name/signature evidence from the Krok 50 call-shape artifact.",
            status="SATISFIED_FROM_ARTIFACT" if payload_wiring.method == "UserClient.setInfo" else "FAILED_FROM_ARTIFACT",
        ),
        _check(
            "manual_operator_confirmation",
            "Human operator confirms testnet-only scope and manual invocation only.",
            "Store operator name, timestamp, and intent note in local run log.",
        ),
    ]

    steps = [
        KeetaTestnetSubmitRunbookStepV1(
            step_id="step_01_collect_artifacts",
            title="Collect Upstream Artifacts",
            phase="PREPARE",
            action="Load Krok 49/50/51/52 artifacts locally and verify hashes and statuses match the runbook.",
            expected_result="All artifact hashes are present and statuses are understood before any command execution.",
            failure_action="Stop and regenerate local artifacts deterministically before continuing.",
        ),
        KeetaTestnetSubmitRunbookStepV1(
            step_id="step_02_preflight_gates",
            title="Run Manual Preflight Checklist",
            phase="PREPARE",
            action="Manually complete env-gate, candidate, method, and operator confirmation checks.",
            expected_result="All required preflight checks are marked complete and no blocker is present.",
            failure_action="Stop; do not proceed to any submit-attempt command path.",
        ),
        KeetaTestnetSubmitRunbookStepV1(
            step_id="step_03_execute_dry_run",
            title="Execute Dry-Run Command",
            phase="DRY_RUN",
            action="Execute the deterministic dry-run sandbox command with no submit flag.",
            command_template=DRY_RUN_COMMAND,
            expected_result="Sandbox result remains DRY_RUN_ONLY and no tx_hash is produced.",
            failure_action="Stop if status is not DRY_RUN_ONLY or if any receipt indicates submit activity.",
        ),
        KeetaTestnetSubmitRunbookStepV1(
            step_id="step_04_manual_submit_future",
            title="Future Explicit Manual Submit Template",
            phase="MANUAL_SUBMIT",
            action="If and only if all checks pass, run the explicit manual submit template in a controlled testnet session.",
            command_template=EXPLICIT_SUBMIT_COMMAND_TEMPLATE,
            expected_result="Any submit attempt is explicitly human-triggered, testnet-only, and captured with evidence.",
            failure_action="Stop immediately if any gate is uncertain, env values are ambiguous, or command context is not testnet.",
        ),
        KeetaTestnetSubmitRunbookStepV1(
            step_id="step_05_post_submit_review",
            title="Post-Submit Verification",
            phase="POST_SUBMIT",
            action="Capture receipts, hashes, and updated sandbox artifacts; verify no secret leakage occurred.",
            expected_result="A complete evidence package exists with sanitized logs and deterministic references.",
            failure_action="Escalate as incident and pause any further submit attempts until root cause review completes.",
        ),
    ]

    stop_conditions = [
        KeetaTestnetSubmitStopConditionV1(
            condition_id="stop_not_testnet",
            condition="Any signal indicates non-testnet network or ambiguous network configuration.",
            action="Stop immediately and clear environment before re-running preflight.",
        ),
        KeetaTestnetSubmitStopConditionV1(
            condition_id="stop_env_gates_missing",
            condition="Any required env gate name is missing from operator checklist.",
            action="Stop and complete env-gate checklist before any command execution.",
        ),
        KeetaTestnetSubmitStopConditionV1(
            condition_id="stop_candidate_not_metadata_string",
            condition="Selected payload candidate type is not METADATA_STRING.",
            action="Stop and regenerate payload wiring/fixture artifacts; do not submit.",
        ),
        KeetaTestnetSubmitStopConditionV1(
            condition_id="stop_sdk_method_mismatch",
            condition="Expected SDK method differs from UserClient.setInfo.",
            action="Stop and re-validate Krok 50 call-shape artifact before proceeding.",
        ),
        KeetaTestnetSubmitStopConditionV1(
            condition_id="stop_secret_marker",
            condition="Any artifact/log output contains secret-like marker or private key material.",
            action="Stop, redact, rotate affected credentials externally, and restart from clean state.",
        ),
        KeetaTestnetSubmitStopConditionV1(
            condition_id="stop_dry_run_unexpected",
            condition="Default run attempted submit, performed network call, performed blockchain write, or exposed/handled private key material unexpectedly.",
            action="Stop and investigate regression before any future submit attempt.",
        ),
    ]

    evidence_checklist = KeetaTestnetSubmitEvidenceChecklistV1(
        evidence_items=[
            "operator identity and timestamp",
            "runbook_hash and manifest_hash",
            "krok49 sandbox_hash and status",
            "krok50 call_shape_hash",
            "krok51 fixture_hash",
            "krok52 wiring_hash",
            "exact command line used (sanitized)",
            "stdout/stderr logs (sanitized)",
            "tx_hash if submit was attempted",
        ],
        capture_command_templates=[
            "python3 -m scripts.run_keeta_testnet_submit_runbook_demo",
            DRY_RUN_COMMAND,
            "cat artifacts/keeta_testnet_submit_sandbox/keeta_testnet_submit_sandbox_result.json",
        ],
        forbidden_markers=[
            "seed_assignment_pattern",
            "private_key_block",
            "secret_json_key_pattern",
            "mnemonic_phrase_pattern",
        ],
    )

    post_submit_verification_checklist = [
        _check(
            "post_submit_receipt_present",
            "If submit was attempted, confirm receipt status and tx_hash were captured.",
            "Attach sandbox receipt summary and tx_hash (if present).",
        ),
        _check(
            "post_submit_no_secret_leak",
            "Confirm exported artifacts/logs contain no secrets, private keys, or seed markers.",
            "Attach sanitized logs and grep output proving forbidden markers are absent.",
        ),
        _check(
            "post_submit_artifact_refresh",
            "Confirm sandbox/result artifacts were refreshed after the attempt and hashes were recorded.",
            "Attach updated artifact paths, hashes, and timestamps.",
        ),
    ]

    strict_warnings = [
        "Manual-only flow: submit must never be automated by agent, API, cron, or trading/execution runtime.",
        "Testnet-only flow: no mainnet mode is allowed under this runbook.",
        "Do not store private keys, seed phrases, or secret env values in artifacts or logs.",
        "Do not alter Krok 49 gates or Krok 52 payload wiring as part of runbook execution.",
        "Dry-run command must be executed and reviewed before any explicit submit command is considered.",
    ]

    expected_payload_shape = {
        "method": "UserClient.setInfo",
        "info_arg_required_fields": ["name", "description", "metadata"],
        "info_arg_field_types": {"name": "string", "description": "string", "metadata": "string"},
        "options_arg": None,
        "selected_candidate_preview": selected_info_payload,
    }

    runbook = KeetaTestnetSubmitRunbookV1(
        generated_at=ts,
        current_status=current_status,
        required_env_gate_names=required_env_gate_names,
        required_local_artifacts=required_local_artifacts,
        required_manual_checks=required_manual_checks,
        selected_payload_candidate_id=selected_candidate_id,
        expected_payload_shape=expected_payload_shape,
        dry_run_command=DRY_RUN_COMMAND,
        explicit_submit_command_template=EXPLICIT_SUBMIT_COMMAND_TEMPLATE,
        steps=steps,
        stop_conditions=stop_conditions,
        evidence_checklist=evidence_checklist,
        post_submit_verification_checklist=post_submit_verification_checklist,
        strict_warnings=strict_warnings,
        runbook_hash="sha256:pending",
    )
    runbook.runbook_hash = _compute_runbook_hash(runbook)
    return runbook


def validate_keeta_testnet_submit_runbook(
    *,
    runbook: KeetaTestnetSubmitRunbookV1,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    expected_env_gates = {ENV_SUBMIT_ENABLED, ENV_NETWORK, ENV_CONFIRM}
    gate_names = set(runbook.required_env_gate_names)
    if gate_names != expected_env_gates:
        errors.append(
            "required_env_gate_names must contain exactly ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED, "
            "ANVIANTA_KEETA_TESTNET_NETWORK, ANVIANTA_KEETA_SET_INFO_CONFIRM"
        )

    if "sandbox-demo" not in runbook.dry_run_command:
        errors.append("dry_run_command must target the sandbox demo command")
    if "--attempt-submit" not in runbook.explicit_submit_command_template:
        errors.append("explicit_submit_command_template must include --attempt-submit")
    if not runbook.explicit_submit_manual_only:
        errors.append("explicit_submit_manual_only must be true")

    if runbook.selected_payload_candidate_type != "METADATA_STRING":
        errors.append("selected_payload_candidate_type must be METADATA_STRING")
    if runbook.expected_sdk_method != "UserClient.setInfo":
        errors.append("expected_sdk_method must be UserClient.setInfo")

    if not runbook.stop_conditions:
        errors.append("runbook must include stop conditions")
    if not runbook.evidence_checklist.evidence_items:
        errors.append("runbook must include evidence checklist items")

    payload = runbook.model_dump(mode="json")
    if _contains_forbidden_marker(payload, FORBIDDEN_SECRET_MARKERS):
        errors.append("runbook contains forbidden secret/private-key markers")
    if _contains_forbidden_marker(payload, FORBIDDEN_ENV_VALUE_MARKERS):
        errors.append("runbook includes forbidden env gate values; only gate names/placeholders are allowed")

    expected_hash = _compute_runbook_hash(runbook)
    if runbook.runbook_hash != expected_hash:
        errors.append("runbook_hash mismatch")

    if not runbook.no_submit_performed:
        errors.append("no_submit_performed must be true")
    if not runbook.no_network_call_performed:
        errors.append("no_network_call_performed must be true")
    if not runbook.no_blockchain_write_performed:
        errors.append("no_blockchain_write_performed must be true")
    if not runbook.no_private_key_handling:
        errors.append("no_private_key_handling must be true")

    return {
        "schema_version": "agent_arena.keeta_testnet_submit_runbook_validation.v1",
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "selected_payload_candidate_type": runbook.selected_payload_candidate_type,
        "expected_sdk_method": runbook.expected_sdk_method,
    }


def build_keeta_testnet_submit_runbook_manifest(
    *,
    runbook: KeetaTestnetSubmitRunbookV1,
    runbook_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitRunbookManifestV1:
    ts = (generated_at or runbook.generated_at).astimezone(UTC).replace(microsecond=0)
    runbook_size_bytes = _size_bytes(runbook.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_testnet_submit_runbook_manifest.v1",
        "runbook_path": str(runbook_path),
        "runbook_hash": runbook.runbook_hash,
        "runbook_size_bytes": runbook_size_bytes,
        "selected_payload_candidate_type": runbook.selected_payload_candidate_type,
        "expected_sdk_method": runbook.expected_sdk_method,
    }
    return KeetaTestnetSubmitRunbookManifestV1(
        generated_at=ts,
        runbook_path=str(runbook_path),
        runbook_hash=runbook.runbook_hash,
        runbook_size_bytes=runbook_size_bytes,
        selected_payload_candidate_type=runbook.selected_payload_candidate_type,
        expected_sdk_method=runbook.expected_sdk_method,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def _render_runbook_markdown(
    *,
    runbook: KeetaTestnetSubmitRunbookV1,
    manifest: KeetaTestnetSubmitRunbookManifestV1,
    validation: dict[str, Any],
) -> str:
    lines: list[str] = [
        "# Keeta Testnet Submit Manual Runbook v1",
        "",
        "## Scope",
        "",
        "- Manual-only governance flow for first future testnet `setInfo` submit attempt.",
        "- Dry-run first. No automatic submit. No mainnet.",
        "- This artifact is deterministic and local-only.",
        "",
        "## Current Status",
        "",
        f"- Krok 49 sandbox status: `{runbook.current_status.get('krok_49_sandbox', {}).get('status')}`",
        f"- Krok 50 call-shape status: `{runbook.current_status.get('krok_50_sdk_call_shape', {}).get('status')}`",
        f"- Krok 51 fixture status: `{runbook.current_status.get('krok_51_account_info_fixture', {}).get('status')}`",
        f"- Krok 52 payload wiring status: `{runbook.current_status.get('krok_52_payload_wiring', {}).get('status')}`",
        "",
        "## Env Gates (Names Only)",
        "",
    ]
    lines.extend(f"- `{name}`" for name in runbook.required_env_gate_names)
    lines.extend(
        [
            "",
            "## Commands",
            "",
            f"- Dry-run command: `{runbook.dry_run_command}`",
            f"- Explicit submit command template (manual-only): `{runbook.explicit_submit_command_template}`",
            "",
            "## Stop Conditions",
            "",
        ]
    )
    lines.extend(f"- `{condition.condition_id}`: {condition.condition}" for condition in runbook.stop_conditions)
    lines.extend(
        [
            "",
            "## Evidence Checklist",
            "",
        ]
    )
    lines.extend(f"- {item}" for item in runbook.evidence_checklist.evidence_items)
    lines.extend(
        [
            "",
            "## Strict Warnings",
            "",
        ]
    )
    lines.extend(f"- {warning}" for warning in runbook.strict_warnings)
    lines.extend(
        [
            "",
            "## Hashes",
            "",
            f"- runbook_hash: `{runbook.runbook_hash}`",
            f"- manifest_hash: `{manifest.manifest_hash}`",
            f"- validation_valid: `{validation.get('valid')}`",
            "",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def export_keeta_testnet_submit_runbook(
    *,
    runbook: KeetaTestnetSubmitRunbookV1,
    runbook_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_PATH,
    manifest_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH,
    markdown_path: Path | None = None,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitRunbookBuildResultV1:
    validation = validate_keeta_testnet_submit_runbook(runbook=runbook)
    manifest = build_keeta_testnet_submit_runbook_manifest(
        runbook=runbook,
        runbook_path=runbook_path,
        generated_at=generated_at,
    )

    runbook_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    runbook_path.write_text(
        json.dumps(runbook.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    if markdown_path is not None:
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(
            _render_runbook_markdown(runbook=runbook, manifest=manifest, validation=validation),
            encoding="utf-8",
        )

    return KeetaTestnetSubmitRunbookBuildResultV1(
        runbook=runbook,
        validation=validation,
        manifest=manifest,
    )
