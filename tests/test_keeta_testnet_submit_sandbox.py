from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_approval import build_keeta_set_info_submit_approval_artifact
from agent_arena.proof.keeta_set_info_submit_dry_run import build_keeta_set_info_submit_dry_run
from agent_arena.proof.keeta_set_info_submit_planner import build_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import build_keeta_set_info_submit_readiness_gate
from agent_arena.proof.keeta_testnet_submit_sandbox import (
    ENV_CONFIRM,
    ENV_NETWORK,
    ENV_SUBMIT_ENABLED,
    EXPLICIT_CONFIRMATION,
    build_keeta_testnet_submit_sandbox_request,
    build_keeta_testnet_submit_sandbox_result,
    export_keeta_testnet_submit_sandbox_result,
)


def _payload():
    return build_keeta_set_info_anchor_payload(
        artifact_type="PUBLIC_DASHBOARD_BUNDLE",
        artifact_hash="sha256:artifact_hash_123",
        artifact_schema_version="agent_arena.public_dashboard_bundle.v1",
        decision_intake_ledger_hash="sha256:decision_intake_hash_123",
        demo_account_execution_ledger_hash="sha256:execution_ledger_hash_123",
        performance_timeline_hash="sha256:timeline_hash_123",
        scorecard_hash="sha256:scorecard_hash_123",
        leaderboard_hash="sha256:leaderboard_hash_123",
        public_dashboard_bundle_hash="sha256:bundle_hash_123",
        generated_at=datetime(2026, 5, 8, 23, 50, 0, tzinfo=UTC),
        previous_anchor_hash="sha256:previous_anchor_hash_123",
    )


def _ready_stack():
    payload = _payload()
    submit_plan = build_keeta_set_info_submit_plan(
        payload=payload,
        generated_at=datetime(2026, 5, 8, 23, 51, 0, tzinfo=UTC),
        future_sdk_method="UserClient.setInfo(metadata)",
        future_submit_mode="GUARDED_SET_INFO_SUBMIT_V1",
        future_wallet_source="WALLET_SOURCE_PENDING_REVIEW",
    )
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    approval = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    return payload, submit_plan, readiness_gate, dry_run, approval


def test_default_mode_is_dry_run_only(monkeypatch) -> None:
    monkeypatch.delenv(ENV_SUBMIT_ENABLED, raising=False)
    monkeypatch.delenv(ENV_NETWORK, raising=False)
    monkeypatch.delenv(ENV_CONFIRM, raising=False)
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    result = build_keeta_testnet_submit_sandbox_result(request=request)
    assert request.mode == "DRY_RUN_ONLY"
    assert result.status.status == "DRY_RUN_ONLY"
    assert result.status.submit_attempted is False


def test_missing_env_gates_block_submit(monkeypatch) -> None:
    monkeypatch.setenv(ENV_SUBMIT_ENABLED, "true")
    monkeypatch.delenv(ENV_NETWORK, raising=False)
    monkeypatch.delenv(ENV_CONFIRM, raising=False)
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        mode="EXPLICIT_TESTNET_SUBMIT_ENABLED",
    )
    result = build_keeta_testnet_submit_sandbox_result(request=request)
    assert result.status.status == "BLOCKED_BY_ENV_GATES"
    assert result.status.submit_attempted is False


def test_partial_env_gates_block_submit(monkeypatch) -> None:
    monkeypatch.setenv(ENV_SUBMIT_ENABLED, "true")
    monkeypatch.setenv(ENV_NETWORK, "testnet")
    monkeypatch.setenv(ENV_CONFIRM, "WRONG")
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        mode="EXPLICIT_TESTNET_SUBMIT_ENABLED",
    )
    result = build_keeta_testnet_submit_sandbox_result(request=request)
    assert result.status.status == "BLOCKED_BY_ENV_GATES"
    assert result.status.submit_attempted is False


def test_all_env_gates_allow_ready_or_sdk_unavailable_without_network(monkeypatch) -> None:
    monkeypatch.setenv(ENV_SUBMIT_ENABLED, "true")
    monkeypatch.setenv(ENV_NETWORK, "testnet")
    monkeypatch.setenv(ENV_CONFIRM, EXPLICIT_CONFIRMATION)
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        mode="EXPLICIT_TESTNET_SUBMIT_ENABLED",
        submit_attempt_requested=False,
    )
    result = build_keeta_testnet_submit_sandbox_result(request=request)
    assert result.status.status in {"READY_FOR_EXPLICIT_TESTNET_SUBMIT", "SDK_METHOD_UNAVAILABLE"}
    assert result.status.submit_attempted is False
    assert result.receipt.attempted_at is None


def test_invalid_payload_produces_invalid_payload_status(monkeypatch) -> None:
    monkeypatch.setenv(ENV_SUBMIT_ENABLED, "true")
    monkeypatch.setenv(ENV_NETWORK, "testnet")
    monkeypatch.setenv(ENV_CONFIRM, EXPLICIT_CONFIRMATION)
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        mode="EXPLICIT_TESTNET_SUBMIT_ENABLED",
    )
    bad_request = request.model_copy(update={"payload_hash": "sha256:bad_hash"})
    result = build_keeta_testnet_submit_sandbox_result(request=bad_request)
    assert result.status.status == "INVALID_PAYLOAD"


def test_invalid_approval_artifact_produces_invalid_approval_status(monkeypatch) -> None:
    monkeypatch.setenv(ENV_SUBMIT_ENABLED, "true")
    monkeypatch.setenv(ENV_NETWORK, "testnet")
    monkeypatch.setenv(ENV_CONFIRM, EXPLICIT_CONFIRMATION)
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    approval_obj = approval.model_dump(mode="json")
    approval_obj["safety_flags"]["no_submit_performed"] = False
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        mode="EXPLICIT_TESTNET_SUBMIT_ENABLED",
    ).model_copy(update={"approval_artifact": approval_obj})
    result = build_keeta_testnet_submit_sandbox_result(request=request)
    assert result.status.status == "INVALID_APPROVAL_ARTIFACT"


def test_exported_artifacts_do_not_include_private_keys_or_env_secrets(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv(ENV_SUBMIT_ENABLED, "false")
    monkeypatch.setenv(ENV_NETWORK, "testnet")
    monkeypatch.setenv(ENV_CONFIRM, EXPLICIT_CONFIRMATION)
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "SENSITIVE_SEED_VALUE")
    payload, submit_plan, readiness_gate, dry_run, approval = _ready_stack()
    request = build_keeta_testnet_submit_sandbox_request(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    result = build_keeta_testnet_submit_sandbox_result(request=request)
    built = export_keeta_testnet_submit_sandbox_result(
        request=request,
        result=result,
        result_path=tmp_path / "keeta_testnet_submit_sandbox_result.json",
        manifest_path=tmp_path / "keeta_testnet_submit_sandbox_manifest.json",
    )
    serialized = json.dumps(
        {
            "request": built.request.model_dump(mode="json"),
            "result": built.result.model_dump(mode="json"),
            "manifest": built.manifest.model_dump(mode="json"),
        }
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert "sensitive_seed_value" not in serialized
    assert '"private_key":' not in serialized
