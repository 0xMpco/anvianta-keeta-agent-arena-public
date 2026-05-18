from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.keeta_set_info_account_info_fixture_v1 import KeetaSetInfoAccountInfoFixtureV1
from agent_arena.contracts.keeta_set_info_sdk_call_shape_v1 import KeetaSetInfoSdkCallShapeV1
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_sandbox_v1 import KeetaTestnetSubmitSandboxResultV1
from agent_arena.proof.keeta_testnet_submit_runbook import (
    build_keeta_testnet_submit_runbook,
    build_keeta_testnet_submit_runbook_manifest,
    export_keeta_testnet_submit_runbook,
    validate_keeta_testnet_submit_runbook,
)
from scripts.run_keeta_set_info_account_info_fixture_demo import run_keeta_set_info_account_info_fixture_demo
from scripts.run_keeta_set_info_sdk_call_shape_demo import run_keeta_set_info_sdk_call_shape_demo
from scripts.run_keeta_testnet_submit_payload_wiring_demo import run_keeta_testnet_submit_payload_wiring_demo
from scripts.run_keeta_testnet_submit_sandbox_demo import run_keeta_testnet_submit_sandbox_demo


def _upstream():
    sdk_demo = run_keeta_set_info_sdk_call_shape_demo()
    fixture_demo = run_keeta_set_info_account_info_fixture_demo()
    wiring_demo = run_keeta_testnet_submit_payload_wiring_demo()
    sandbox_demo = run_keeta_testnet_submit_sandbox_demo(attempt_submit=False)
    return (
        KeetaSetInfoSdkCallShapeV1.model_validate(sdk_demo["call_shape"]),
        KeetaSetInfoAccountInfoFixtureV1.model_validate(fixture_demo["fixture"]),
        KeetaTestnetSubmitPayloadWiringV1.model_validate(wiring_demo["wiring"]),
        KeetaTestnetSubmitSandboxResultV1.model_validate(sandbox_demo["result"]),
    )


def test_runbook_includes_required_env_gate_names() -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
    )
    assert set(runbook.required_env_gate_names) == {
        "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED",
        "ANVIANTA_KEETA_TESTNET_NETWORK",
        "ANVIANTA_KEETA_SET_INFO_CONFIRM",
    }


def test_runbook_includes_commands_and_manual_only_submit_template() -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
    )
    assert "agent-arena-run-keeta-testnet-submit-sandbox-demo" in runbook.dry_run_command
    assert "--attempt-submit" in runbook.explicit_submit_command_template
    assert runbook.explicit_submit_manual_only is True


def test_runbook_includes_stop_conditions_and_evidence_checklist() -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
    )
    assert len(runbook.stop_conditions) > 0
    assert len(runbook.evidence_checklist.evidence_items) > 0


def test_runbook_manual_check_accepts_safe_non_dry_default_run() -> None:
    sdk, fixture, wiring, sandbox = _upstream()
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
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=safe_non_dry,
    )
    check = next(item for item in runbook.required_manual_checks if item.check_id == "sandbox_dry_run_only_confirmed")
    assert check.status == "SATISFIED_FROM_ARTIFACT"


def test_runbook_does_not_include_secrets_or_env_values(tmp_path: Path) -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
    )
    built = export_keeta_testnet_submit_runbook(
        runbook=runbook,
        runbook_path=tmp_path / "keeta_testnet_submit_runbook.json",
        manifest_path=tmp_path / "keeta_testnet_submit_runbook_manifest.json",
        markdown_path=tmp_path / "keeta_testnet_submit_runbook.md",
    )
    serialized = json.dumps(
        {
            "runbook": built.runbook.model_dump(mode="json"),
            "manifest": built.manifest.model_dump(mode="json"),
        }
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized
    assert "anvianta_keeta_testnet_submit_enabled=true" not in serialized
    assert "anvianta_keeta_testnet_network=testnet" not in serialized
    assert "i_understand_this_writes_to_testnet" not in serialized


def test_runbook_selected_candidate_and_sdk_method() -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
    )
    assert runbook.selected_payload_candidate_type == "METADATA_STRING"
    assert runbook.expected_sdk_method == "UserClient.setInfo"


def test_runbook_hash_deterministic() -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    ts = datetime(2026, 5, 9, 0, 56, 0, tzinfo=UTC)
    a = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
        generated_at=ts,
    )
    b = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
        generated_at=ts,
    )
    assert a.runbook_hash == b.runbook_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    sdk, fixture, wiring, sandbox = _upstream()
    ts = datetime(2026, 5, 9, 0, 57, 0, tzinfo=UTC)
    runbook = build_keeta_testnet_submit_runbook(
        sdk_call_shape=sdk,
        account_info_fixture=fixture,
        payload_wiring=wiring,
        sandbox_result=sandbox,
        generated_at=ts,
    )
    validation = validate_keeta_testnet_submit_runbook(runbook=runbook)
    assert validation["valid"] is True
    a = build_keeta_testnet_submit_runbook_manifest(
        runbook=runbook,
        runbook_path=tmp_path / "keeta_testnet_submit_runbook.json",
        generated_at=ts,
    )
    b = build_keeta_testnet_submit_runbook_manifest(
        runbook=runbook,
        runbook_path=tmp_path / "keeta_testnet_submit_runbook.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
