from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.keeta_set_info_account_info_fixture_v1 import KeetaSetInfoAccountInfoFixtureV1
from agent_arena.contracts.keeta_set_info_sdk_call_shape_v1 import KeetaSetInfoSdkCallShapeV1
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_runbook_v1 import (
    KeetaTestnetSubmitRunbookManifestV1,
    KeetaTestnetSubmitRunbookV1,
)
from agent_arena.contracts.keeta_testnet_submit_sandbox_v1 import KeetaTestnetSubmitSandboxResultV1
from agent_arena.proof.keeta_testnet_submit_preflight_snapshot import (
    build_keeta_testnet_submit_preflight_manifest,
    build_keeta_testnet_submit_preflight_snapshot,
    export_keeta_testnet_submit_preflight_snapshot,
    validate_keeta_testnet_submit_preflight_snapshot,
)
from scripts.run_keeta_set_info_account_info_fixture_demo import run_keeta_set_info_account_info_fixture_demo
from scripts.run_keeta_set_info_sdk_call_shape_demo import run_keeta_set_info_sdk_call_shape_demo
from scripts.run_keeta_testnet_submit_payload_wiring_demo import run_keeta_testnet_submit_payload_wiring_demo
from scripts.run_keeta_testnet_submit_runbook_demo import run_keeta_testnet_submit_runbook_demo
from scripts.run_keeta_testnet_submit_sandbox_demo import run_keeta_testnet_submit_sandbox_demo


def _upstream():
    runbook_demo = run_keeta_testnet_submit_runbook_demo()
    sandbox_demo = run_keeta_testnet_submit_sandbox_demo(attempt_submit=False)
    sdk_demo = run_keeta_set_info_sdk_call_shape_demo()
    fixture_demo = run_keeta_set_info_account_info_fixture_demo()
    wiring_demo = run_keeta_testnet_submit_payload_wiring_demo()
    return (
        KeetaTestnetSubmitRunbookV1.model_validate(runbook_demo["runbook"]),
        KeetaTestnetSubmitRunbookManifestV1.model_validate(runbook_demo["manifest"]),
        KeetaTestnetSubmitSandboxResultV1.model_validate(sandbox_demo["result"]),
        KeetaSetInfoSdkCallShapeV1.model_validate(sdk_demo["call_shape"]),
        KeetaSetInfoAccountInfoFixtureV1.model_validate(fixture_demo["fixture"]),
        KeetaTestnetSubmitPayloadWiringV1.model_validate(wiring_demo["wiring"]),
    )


def test_snapshot_includes_required_hashes_and_statuses() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": False,
            "ANVIANTA_KEETA_TESTNET_NETWORK": False,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": False,
        },
    )
    assert snapshot.runbook_hash.startswith("sha256:")
    assert snapshot.runbook_manifest_hash.startswith("sha256:")
    assert snapshot.sandbox_hash.startswith("sha256:")
    assert snapshot.sdk_call_shape_hash.startswith("sha256:")
    assert snapshot.account_info_fixture_hash.startswith("sha256:")
    assert snapshot.payload_wiring_hash.startswith("sha256:")
    assert isinstance(snapshot.sandbox_status, str) and snapshot.sandbox_status
    assert isinstance(snapshot.sdk_call_shape_status, str) and snapshot.sdk_call_shape_status
    assert isinstance(snapshot.account_info_fixture_status, str) and snapshot.account_info_fixture_status
    assert isinstance(snapshot.payload_wiring_status, str) and snapshot.payload_wiring_status


def test_snapshot_candidate_and_method() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
    )
    assert snapshot.selected_payload_candidate_type == "METADATA_STRING"
    assert snapshot.expected_sdk_method == "UserClient.setInfo"


def test_env_gates_export_only_booleans_not_values() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
            "ANVIANTA_KEETA_TESTNET_NETWORK": True,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
        },
    )
    assert all(isinstance(v, bool) for v in snapshot.env_gates.gate_states.values())
    serialized = json.dumps(snapshot.model_dump(mode="json")).lower()
    assert "anvianta_keeta_testnet_submit_enabled=true" not in serialized
    assert "anvianta_keeta_testnet_network=testnet" not in serialized
    assert "i_understand_this_writes_to_testnet" not in serialized


def test_missing_env_gates_still_structurally_ready_for_manual_attempt() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": False,
            "ANVIANTA_KEETA_TESTNET_NETWORK": False,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": False,
        },
    )
    assert snapshot.status.status == "READY_FOR_MANUAL_TESTNET_ATTEMPT"
    assert snapshot.env_gates.all_true is False


def test_all_env_gates_true_can_be_ready_for_manual_attempt() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
            "ANVIANTA_KEETA_TESTNET_NETWORK": True,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
        },
    )
    assert snapshot.status.status == "READY_FOR_MANUAL_TESTNET_ATTEMPT"


def test_safe_non_dry_status_does_not_trigger_stop_condition_drift() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    safe_non_dry = sandbox.model_copy(
        update={
            "status": sandbox.status.model_copy(
                update={
                    "status": "SDK_METHOD_UNAVAILABLE",
                    "valid": False,
                    "dry_run_only": False,
                    "submit_attempted": False,
                }
            ),
            "receipt": sandbox.receipt.model_copy(update={"tx_hash": None}),
            "no_automatic_submit": True,
            "no_private_key_stored": True,
        }
    )
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=safe_non_dry,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
            "ANVIANTA_KEETA_TESTNET_NETWORK": True,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
        },
    )
    assert "stop_dry_run_unexpected" not in snapshot.stop_conditions_summary["critical_failures"]
    assert snapshot.status.status == "READY_FOR_MANUAL_TESTNET_ATTEMPT"


def test_stop_dry_run_unexpected_triggers_when_default_run_attempts_submit() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    unexpected = sandbox.model_copy(
        update={
            "status": sandbox.status.model_copy(
                update={
                    "status": "SUBMIT_ATTEMPTED",
                    "valid": False,
                    "dry_run_only": False,
                    "submit_attempted": True,
                }
            ),
            "receipt": sandbox.receipt.model_copy(update={"tx_hash": "0xabc123"}),
        }
    )
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=unexpected,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
            "ANVIANTA_KEETA_TESTNET_NETWORK": True,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
        },
    )
    assert "stop_dry_run_unexpected" in snapshot.stop_conditions_summary["critical_failures"]
    assert snapshot.status.status == "BLOCKED"


def test_no_secrets_private_keys_in_artifact(tmp_path: Path) -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
    )
    built = export_keeta_testnet_submit_preflight_snapshot(
        snapshot=snapshot,
        preflight_snapshot_path=tmp_path / "keeta_testnet_submit_preflight_snapshot.json",
        manifest_path=tmp_path / "keeta_testnet_submit_preflight_snapshot_manifest.json",
    )
    serialized = json.dumps(
        {"snapshot": built.snapshot.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized


def test_snapshot_hash_deterministic() -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    ts = datetime(2026, 5, 9, 1, 16, 0, tzinfo=UTC)
    env = {
        "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
        "ANVIANTA_KEETA_TESTNET_NETWORK": True,
        "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
    }
    a = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        generated_at=ts,
        env_gate_overrides=env,
    )
    b = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        generated_at=ts,
        env_gate_overrides=env,
    )
    assert a.preflight_snapshot_hash == b.preflight_snapshot_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    runbook, runbook_manifest, sandbox, sdk, fixture, wiring = _upstream()
    ts = datetime(2026, 5, 9, 1, 17, 0, tzinfo=UTC)
    snapshot = build_keeta_testnet_submit_preflight_snapshot(
        runbook=runbook,
        runbook_manifest=runbook_manifest,
        sandbox_result=sandbox,
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        generated_at=ts,
        env_gate_overrides={
            "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
            "ANVIANTA_KEETA_TESTNET_NETWORK": True,
            "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
        },
    )
    validation = validate_keeta_testnet_submit_preflight_snapshot(snapshot=snapshot)
    assert validation.valid is True
    a = build_keeta_testnet_submit_preflight_manifest(
        snapshot=snapshot,
        preflight_snapshot_path=tmp_path / "keeta_testnet_submit_preflight_snapshot.json",
        generated_at=ts,
    )
    b = build_keeta_testnet_submit_preflight_manifest(
        snapshot=snapshot,
        preflight_snapshot_path=tmp_path / "keeta_testnet_submit_preflight_snapshot.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
