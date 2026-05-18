from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from agent_arena.api.activity_feed import log_activity_event
from agent_arena.api.internal_demo_runner import run_internal_demo_script_only
from agent_arena.contracts.agent_connection_v1 import AgentHandshakeResponseV1
from agent_arena.contracts.agent_runtime_adapter_v1 import AgentRuntimeAdapterCatalogV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1
from agent_arena.contracts.proof_anchor_dashboard_panel_v1 import ProofAnchorDashboardPanelV1
from agent_arena.dashboard.agent_performance_timeline import (
    DEFAULT_AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    DEFAULT_AGENT_PERFORMANCE_TIMELINE_PATH,
    export_agent_performance_timeline,
)
from agent_arena.dashboard.agent_performance_scorecard import (
    DEFAULT_AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    DEFAULT_AGENT_PERFORMANCE_SCORECARDS_PATH,
    export_agent_performance_scorecards,
)
from agent_arena.dashboard.public_leaderboard import (
    DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH,
    DEFAULT_PUBLIC_LEADERBOARD_PATH,
    export_public_leaderboard,
)
from agent_arena.dashboard.leaderboard_split import (
    DEFAULT_LEADERBOARD_SPLIT_PATH,
    write_leaderboard_split_artifact,
)
from agent_arena.dashboard.public_agent_profile import (
    DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH,
    DEFAULT_PUBLIC_AGENT_PROFILES_PATH,
    export_public_agent_profiles,
)
from agent_arena.dashboard.public_dashboard_bundle import (
    DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH,
    DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH,
    export_public_dashboard_bundle,
)
from agent_arena.dashboard.frontend_api_contract_snapshot import (
    DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH,
    DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH,
    export_frontend_api_contract_snapshot,
)
from agent_arena.dashboard.frontend_page_blueprint import (
    DEFAULT_FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH,
    DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH,
    export_frontend_page_blueprint,
)
from agent_arena.dashboard.frontend_design_system import (
    DEFAULT_FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH,
    DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH,
    export_frontend_design_system,
)
from agent_arena.dashboard.frontend_build_prompt_pack import (
    DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH,
    DEFAULT_FRONTEND_BUILD_PROMPT_PACK_PATH,
    export_frontend_build_prompt_pack,
)
from agent_arena.dashboard.proof_anchor_dashboard_panel import (
    DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH,
    DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
)
from agent_arena.proof.keeta_set_info_anchor import (
    DEFAULT_KEETA_SET_INFO_ANCHOR_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH,
)
from agent_arena.proof.keeta_set_info_submit_planner import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH,
)
from agent_arena.proof.keeta_set_info_submit_readiness_gate import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH,
)
from agent_arena.proof.keeta_set_info_submit_dry_run import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH,
)
from agent_arena.proof.keeta_set_info_submit_approval import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH,
)
from agent_arena.proof.keeta_testnet_submit_sandbox import (
    DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH,
    DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH,
)
from agent_arena.proof.keeta_set_info_sdk_call_shape import (
    DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH,
)
from agent_arena.proof.keeta_set_info_account_info_fixture import (
    DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH,
)
from agent_arena.proof.keeta_testnet_submit_payload_wiring import (
    DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH,
    DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH,
)
from agent_arena.proof.keeta_testnet_submit_runbook import (
    DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH,
    DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_PATH,
)
from agent_arena.proof.keeta_testnet_submit_preflight_snapshot import (
    DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH,
    DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH,
)
from agent_arena.proof.keeta_testnet_manual_submit_executor import (
    DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH,
    DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH,
)
from agent_arena.proof.proof_anchor_governance_bundle import (
    DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH,
    DEFAULT_PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH,
)
from agent_arena.dashboard.arena_lobby import build_arena_lobby_state
from agent_arena.kernel.dashboard_export import build_dashboard_state
from agent_arena.keeta.sdk_bridge import (
    run_keeta_bridge_dry_run,
)
from agent_arena.kernel.manifest_chain import validate_manifest_chain
from agent_arena.sdk.client import ArenaClient
from agent_arena.services.demo_runtime import (
    build_leaderboard_direct,
    build_manifest_direct,
    run_round_direct,
)
from agent_arena.storage.jsonl_store import read_jsonl
from scripts.run_agent_connection_handshake_demo import run_agent_connection_handshake_demo
from scripts.run_agent_registration_demo import run_agent_registration_demo
from scripts.run_agent_runtime_adapter_catalog_demo import run_agent_runtime_adapter_catalog_demo
from scripts.run_keeta_set_info_anchor_demo import run_keeta_set_info_anchor_demo
from scripts.run_keeta_set_info_submit_approval_demo import run_keeta_set_info_submit_approval_demo
from scripts.run_keeta_set_info_submit_dry_run_demo import run_keeta_set_info_submit_dry_run_demo
from scripts.run_keeta_set_info_submit_planner_demo import run_keeta_set_info_submit_planner_demo
from scripts.run_keeta_set_info_submit_readiness_gate_demo import run_keeta_set_info_submit_readiness_gate_demo
from scripts.run_keeta_testnet_submit_sandbox_demo import run_keeta_testnet_submit_sandbox_demo
from scripts.run_keeta_set_info_sdk_call_shape_demo import run_keeta_set_info_sdk_call_shape_demo
from scripts.run_keeta_set_info_account_info_fixture_demo import run_keeta_set_info_account_info_fixture_demo
from scripts.run_keeta_testnet_submit_payload_wiring_demo import run_keeta_testnet_submit_payload_wiring_demo
from scripts.run_keeta_testnet_submit_runbook_demo import run_keeta_testnet_submit_runbook_demo
from scripts.run_keeta_testnet_submit_preflight_snapshot_demo import run_keeta_testnet_submit_preflight_snapshot_demo
from scripts.run_keeta_testnet_manual_submit_executor import run_keeta_testnet_manual_submit_executor_demo
from scripts.run_proof_anchor_governance_bundle_demo import run_proof_anchor_governance_bundle_demo
from scripts.run_proof_anchor_dashboard_panel_demo import run_proof_anchor_dashboard_panel_demo
from agent_arena.api.reviewer_artifacts import (
    environment_mode,
    evidence_pack as reviewer_evidence_pack,
    keeta_receipt as reviewer_keeta_receipt,
    keeta_report as reviewer_keeta_report,
    leaderboard_confidence as reviewer_leaderboard_confidence,
    now_iso,
    release_summary as reviewer_release_summary,
    reviewer_overview,
    reviewer_status,
)


ROOT = Path(__file__).resolve().parents[2]
DECISIONS_PATH = ROOT / "runtime" / "decisions" / "decisions_v1.jsonl"
LEADERBOARD_PATH = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
MANIFEST_PATH = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
CHAIN_PATH = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"
DASHBOARD_PATH = ROOT / "runtime" / "dashboard" / "dashboard_state_v1.json"
AGENTS_PATH = ROOT / "runtime" / "agents" / "agents_v1.json"
ROUND_RESULT_PATH = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"
CHAIN_VALIDATION_PATH = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"
SDK_DEMO_PATH = ROOT / "runtime" / "sdk_demo" / "sdk_demo_result_v1.json"
REPLAY_WINDOW_PATH = ROOT / "runtime" / "contexts" / "replay_window_v1.jsonl"
REPLAY_METADATA_PATH = ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json"
REPLAY_DECISIONS_PATH = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"
REPLAY_RUNS_DIR = ROOT / "runtime" / "replay_runs"
KEETA_ANCHOR_PATH = ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json"
KEETA_SDK_INTROSPECTION_PATH = ROOT / "runtime" / "keeta" / "keeta_sdk_introspection_v1.json"
TOKEN_SPEC_PATH = ROOT / "runtime" / "token" / "token_utility_spec_v1.json"
TOKEN_STAKES_PATH = ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json"
TOURNAMENT_PREVIEW_PATH = ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json"
REPUTATION_PROFILES_PATH = ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json"
FULL_DEMO_RESULT_PATH = ROOT / "runtime" / "demo" / "full_demo_result_v1.json"
KEETA_BRIDGE_DRY_RUN_PATH = ROOT / "runtime" / "keeta" / "keeta_bridge_dry_run_v1.json"
KEETA_TESTNET_SUBMIT_PATH = ROOT / "runtime" / "keeta" / "keeta_testnet_submit_result_v1.json"
DECISION_INTAKE_LEDGER_PATH = ROOT / "artifacts" / "decision_intake_ledger" / "decision_intake_ledger.jsonl"
DEMO_ACCOUNT_EXECUTION_LEDGER_PATH = ROOT / "artifacts" / "demo_account_execution_ledger" / "demo_account_execution_ledger.jsonl"
AGENT_PERFORMANCE_TIMELINE_PATH = DEFAULT_AGENT_PERFORMANCE_TIMELINE_PATH
AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH = DEFAULT_AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH
AGENT_PERFORMANCE_SCORECARDS_PATH = DEFAULT_AGENT_PERFORMANCE_SCORECARDS_PATH
AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH = DEFAULT_AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH
PUBLIC_LEADERBOARD_PATH = DEFAULT_PUBLIC_LEADERBOARD_PATH
PUBLIC_LEADERBOARD_MANIFEST_PATH = DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH
LEADERBOARD_SPLIT_PATH = DEFAULT_LEADERBOARD_SPLIT_PATH
PUBLIC_AGENT_PROFILES_PATH = DEFAULT_PUBLIC_AGENT_PROFILES_PATH
PUBLIC_AGENT_PROFILE_MANIFEST_PATH = DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH
PUBLIC_DASHBOARD_BUNDLE_PATH = DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH
PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH = DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH
FRONTEND_API_CONTRACT_SNAPSHOT_PATH = DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH
FRONTEND_API_CONTRACT_MANIFEST_PATH = DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH
FRONTEND_PAGE_BLUEPRINT_PATH = DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH
FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH = DEFAULT_FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH
FRONTEND_DESIGN_SYSTEM_PATH = DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH
FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH = DEFAULT_FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH
FRONTEND_BUILD_PROMPT_PACK_PATH = DEFAULT_FRONTEND_BUILD_PROMPT_PACK_PATH
FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH = DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH
KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH = DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH
KEETA_SET_INFO_ANCHOR_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_ANCHOR_MANIFEST_PATH
KEETA_SET_INFO_SUBMIT_PLAN_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH
KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH
KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH
KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH
KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH
KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH
KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH
KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH
KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH
KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH
KEETA_SET_INFO_SDK_CALL_SHAPE_PATH = DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_PATH
KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH
KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH = DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH
KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH = DEFAULT_KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH
KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH
KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH
KEETA_TESTNET_SUBMIT_RUNBOOK_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_PATH
KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH
KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH
KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH = DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH
KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH
KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH
PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH = DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH
PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH = DEFAULT_PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH
PROOF_ANCHOR_DASHBOARD_PANEL_PATH = DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH
PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH = DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH

router = APIRouter()


def _client() -> ArenaClient:
    return ArenaClient()


def _run_module(module: str) -> dict[str, Any]:
    result = run_internal_demo_script_only(repo_root=ROOT, module=module)
    if not result.ok:
        raise HTTPException(
            status_code=502,
            detail={
                "status": "DEMO_SCRIPT_FAILED",
                "module": module,
                "returncode": result.returncode,
                "error": result.error,
                "stderr": result.stderr,
            },
        )
    if result.parsed_json is not None:
        return result.parsed_json
    return {"status": "OK", "raw_stdout": result.stdout}


def _build_public_agent_profiles_payload():
    registration_payload = run_agent_registration_demo()
    registration_snapshot = AgentRegistrationSnapshotV1.model_validate(registration_payload["snapshot"])

    runtime_adapter_payload = run_agent_runtime_adapter_catalog_demo()
    runtime_adapter_catalog = AgentRuntimeAdapterCatalogV1.model_validate(runtime_adapter_payload["catalog"])

    handshake_payload = run_agent_connection_handshake_demo()
    handshake_responses = [AgentHandshakeResponseV1.model_validate(row["response"]) for row in handshake_payload["results"]]

    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    leaderboard_built = export_public_leaderboard(
        scorecards=scorecards_built.scorecards,
        source_scorecards_hash=scorecards_built.scorecards_hash,
        leaderboard_path=PUBLIC_LEADERBOARD_PATH,
        manifest_path=PUBLIC_LEADERBOARD_MANIFEST_PATH,
    )
    return export_public_agent_profiles(
        registration_snapshot=registration_snapshot,
        runtime_adapter_catalog=runtime_adapter_catalog,
        timeline=timeline_built.timeline,
        scorecards=scorecards_built.scorecards,
        source_scorecards_hash=scorecards_built.scorecards_hash,
        leaderboard=leaderboard_built.leaderboard,
        handshake_responses=handshake_responses,
        profiles_path=PUBLIC_AGENT_PROFILES_PATH,
        manifest_path=PUBLIC_AGENT_PROFILE_MANIFEST_PATH,
    )


def _build_public_dashboard_bundle_payload():
    registration_payload = run_agent_registration_demo()
    registration_snapshot = AgentRegistrationSnapshotV1.model_validate(registration_payload["snapshot"])
    arena_lobby_state = build_arena_lobby_state(registration_snapshot=registration_snapshot)

    runtime_adapter_payload = run_agent_runtime_adapter_catalog_demo()
    runtime_adapter_catalog = AgentRuntimeAdapterCatalogV1.model_validate(runtime_adapter_payload["catalog"])

    handshake_payload = run_agent_connection_handshake_demo()
    handshake_responses = [AgentHandshakeResponseV1.model_validate(row["response"]) for row in handshake_payload["results"]]

    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    leaderboard_built = export_public_leaderboard(
        scorecards=scorecards_built.scorecards,
        source_scorecards_hash=scorecards_built.scorecards_hash,
        leaderboard_path=PUBLIC_LEADERBOARD_PATH,
        manifest_path=PUBLIC_LEADERBOARD_MANIFEST_PATH,
    )
    public_profiles_built = export_public_agent_profiles(
        registration_snapshot=registration_snapshot,
        runtime_adapter_catalog=runtime_adapter_catalog,
        timeline=timeline_built.timeline,
        scorecards=scorecards_built.scorecards,
        source_scorecards_hash=scorecards_built.scorecards_hash,
        leaderboard=leaderboard_built.leaderboard,
        handshake_responses=handshake_responses,
        profiles_path=PUBLIC_AGENT_PROFILES_PATH,
        manifest_path=PUBLIC_AGENT_PROFILE_MANIFEST_PATH,
    )
    proof_anchor_panel_demo = run_proof_anchor_dashboard_panel_demo(
        panel_path=PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
        manifest_path=PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH,
    )
    proof_anchor_panel = ProofAnchorDashboardPanelV1.model_validate(proof_anchor_panel_demo["panel"])
    return export_public_dashboard_bundle(
        arena_lobby_state=arena_lobby_state,
        public_leaderboard=leaderboard_built.leaderboard,
        public_agent_profiles=public_profiles_built.profiles,
        scorecards=scorecards_built.scorecards,
        timeline=timeline_built.timeline,
        runtime_adapter_catalog=runtime_adapter_catalog,
        proof_anchor_panel=proof_anchor_panel,
        bundle_path=PUBLIC_DASHBOARD_BUNDLE_PATH,
        manifest_path=PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH,
    )


@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ANVIANTA",
        "environment_mode": environment_mode(),
        "env": environment_mode(),
        "timestamp": now_iso(),
        "mode": "local_only",
        "arena_mode": "SIGNAL_ARENA_V1",
        "demo_mode": os.getenv("ANVIANTA_DEMO_MODE", "true").strip().lower() not in {"0", "false", "no", "off"},
    }


@router.get("/status")
def status() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ANVIANTA",
        "environment_mode": environment_mode(),
        "timestamp": now_iso(),
        "api_surface": "demo_readiness",
        "reviewer_status_url": "/reviewer/status",
        "limitations": [
            "Demo/paper runtime only.",
            "Keeta is optional evidence augmentation, not a hard release dependency.",
            "Explorer confirmation pending.",
        ],
    }


@router.get("/version")
def version() -> dict[str, Any]:
    return {
        "service": "ANVIANTA",
        "api_version": "0.2.0",
        "artifact_api_version": "anvianta.reviewer_artifact_api.v1",
        "timestamp": now_iso(),
    }


@router.get("/reviewer/status")
def get_reviewer_status() -> dict[str, Any]:
    return reviewer_status()


@router.get("/reviewer/release-summary")
def get_reviewer_release_summary() -> dict[str, Any]:
    return reviewer_release_summary()


@router.get("/reviewer/evidence-pack")
def get_reviewer_evidence_pack() -> dict[str, Any]:
    return reviewer_evidence_pack()


@router.get("/reviewer/keeta-receipt")
def get_reviewer_keeta_receipt() -> dict[str, Any]:
    return reviewer_keeta_receipt()


@router.get("/reviewer/keeta-report")
def get_reviewer_keeta_report() -> dict[str, Any]:
    return reviewer_keeta_report()


@router.get("/reviewer/leaderboard-confidence")
def get_reviewer_leaderboard_confidence() -> dict[str, Any]:
    return reviewer_leaderboard_confidence()


@router.get("/reviewer/overview")
def get_reviewer_overview() -> dict[str, Any]:
    return reviewer_overview()


@router.get("/arena/status")
def get_arena_status() -> dict[str, Any]:
    from datetime import UTC, datetime

    demo_tournament_state_path = ROOT / "runtime" / "demo_tournament" / "latest_state.json"
    tournament_summary: dict[str, Any] = {}
    if demo_tournament_state_path.exists():
        try:
            raw = json.loads(demo_tournament_state_path.read_text(encoding="utf-8"))
            tournament_summary = {
                "tournament_id": raw.get("tournament_id"),
                "active_round_id": raw.get("active_round_id"),
                "tick_count": raw.get("tick_count", 0),
                "agent_count": len(raw.get("agents", {})),
                "leaderboard_top3": raw.get("leaderboard", [])[:3],
                "updated_at": raw.get("updated_at"),
            }
        except Exception:
            tournament_summary = {"error": "state parse failed"}

    agents_payload: list[dict[str, Any]] = []
    if AGENTS_PATH.exists():
        try:
            raw_agents = json.loads(AGENTS_PATH.read_text(encoding="utf-8"))
            agents_payload = raw_agents.get("agents", [])
        except Exception:
            pass

    leaderboard_payload: list[dict[str, Any]] = []
    if LEADERBOARD_PATH.exists():
        try:
            raw_lb = json.loads(LEADERBOARD_PATH.read_text(encoding="utf-8"))
            leaderboard_payload = raw_lb.get("rows", [])
        except Exception:
            pass

    return {
        "status": "ok",
        "arena_mode": "SIGNAL_ARENA_V1",
        "demo_mode": True,
        "env": os.getenv("ANVIANTA_ENV", "demo"),
        "safety": {
            "no_live_trading": True,
            "no_custody": True,
            "no_wallets": True,
            "no_keeta_live_submit": True,
            "paper_only": True,
        },
        "agent_count": len(agents_payload),
        "leaderboard_rows": len(leaderboard_payload),
        "demo_tournament": tournament_summary,
        "updated_at": datetime.now(UTC).isoformat(),
    }


@router.get("/contexts/latest")
def get_latest_context() -> dict[str, Any]:
    context = _client().get_latest_context()
    return context.model_dump(mode="json")


@router.get("/contexts/{context_id}")
def get_context_by_id(context_id: str) -> dict[str, Any]:
    try:
        context = _client().get_context_by_id(context_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return context.model_dump(mode="json")


@router.get("/agents")
def get_agents() -> dict[str, Any]:
    agents = [a.model_dump(mode="json") for a in _client().list_agents()]
    return {"count": len(agents), "agents": agents}


@router.get("/agents/demo-strategies")
def get_demo_agent_strategies() -> dict[str, Any]:
    _client().ensure_sdk_agents_registered()
    if not AGENTS_PATH.exists():
        raise HTTPException(status_code=404, detail="Agent registry not found.")
    payload = json.loads(AGENTS_PATH.read_text(encoding="utf-8"))
    rows = []
    for agent in payload.get("agents", []):
        agent_id = str(agent.get("agent_id") or "")
        if not agent_id.startswith("sdk_"):
            continue
        meta = agent.get("metadata") or {}
        rows.append(
            {
                "agent_id": agent_id,
                "display_name": agent.get("display_name"),
                "strategy_label": meta.get("strategy_label") or meta.get("strategy_hint"),
                "strategy_description": meta.get("strategy_description"),
                "status": agent.get("status"),
                "mode": agent.get("mode"),
            }
        )
    rows.sort(key=lambda r: str(r.get("agent_id")))
    return {"status": "OK", "count": len(rows), "strategies": rows}


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str) -> dict[str, Any]:
    for agent in _client().list_agents():
        if agent.agent_id == agent_id:
            return agent.model_dump(mode="json")
    raise HTTPException(status_code=404, detail=f"Unknown agent_id: {agent_id}")


@router.post("/decisions")
def post_decision(payload: dict[str, Any]) -> dict[str, Any]:
    result = _client().submit_decision(payload)
    if result.get("status") == "REJECTED":
        raise HTTPException(status_code=400, detail=result.get("error", "Decision rejected"))
    return {
        "status": result["status"],
        "payload_hash": result.get("decision_hash"),
        "decision": result.get("decision"),
    }


@router.get("/decisions/latest")
def get_latest_decision() -> dict[str, Any]:
    rows = read_jsonl(DECISIONS_PATH)
    if not rows:
        raise HTTPException(status_code=404, detail="No decisions available.")
    return rows[-1]


@router.post("/arena/run-round")
def run_round() -> dict[str, Any]:
    return run_round_direct(mode="fixture")


@router.get("/leaderboard")
def get_leaderboard() -> dict[str, Any]:
    if not LEADERBOARD_PATH.exists():
        raise HTTPException(status_code=404, detail="Leaderboard artifact not found.")
    return json.loads(LEADERBOARD_PATH.read_text(encoding="utf-8"))


@router.post("/arena/build-leaderboard")
def build_leaderboard() -> dict[str, Any]:
    return build_leaderboard_direct(mode="fixture")


@router.post("/arena/build-manifest")
def build_manifest() -> dict[str, Any]:
    return build_manifest_direct()


@router.get("/manifest/latest")
def get_latest_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        raise HTTPException(status_code=404, detail="Manifest artifact not found.")
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@router.get("/manifest-chain/validate")
def get_manifest_chain_validation() -> dict[str, Any]:
    return validate_manifest_chain(CHAIN_PATH)


@router.post("/demo/run-sdk-demo")
def run_sdk_demo() -> dict[str, Any]:
    return _run_module("scripts.run_sdk_demo")


@router.post("/demo/run-full-demo")
def post_run_full_demo(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    args: list[str] = []
    if "rows" in payload:
        args += ["--rows", str(int(payload["rows"]))]
    if "decision_rows" in payload:
        args += ["--decision-rows", str(int(payload["decision_rows"]))]
    if "start_index" in payload:
        args += ["--start-index", str(int(payload["start_index"]))]
    if "symbol" in payload:
        args += ["--symbol", str(payload["symbol"])]
    result = run_internal_demo_script_only(repo_root=ROOT, module="scripts.run_full_demo", args=args)
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.get("/demo/full-demo-result/latest")
def get_full_demo_result_latest() -> dict[str, Any]:
    if not FULL_DEMO_RESULT_PATH.exists():
        raise HTTPException(status_code=404, detail="Full demo result not found. Run full demo first.")
    return json.loads(FULL_DEMO_RESULT_PATH.read_text(encoding="utf-8"))


@router.get("/dashboard/state")
def get_dashboard_state() -> dict[str, Any]:
    if DASHBOARD_PATH.exists():
        cached = json.loads(DASHBOARD_PATH.read_text(encoding="utf-8"))
        if (
            "keeta_anchor_preview" in cached
            and cached["keeta_anchor_preview"].get("tx_status") is not None
            and cached["keeta_anchor_preview"].get("bridge_status") is not None
            and cached["keeta_anchor_preview"].get("sdk_introspection_status") is not None
            and cached["keeta_anchor_preview"].get("testnet_submit_status") is not None
            and cached["keeta_anchor_preview"].get("submit_mode") is not None
            and "tournament_preview" in cached
            and "reputation_preview" in cached
            and "activity_aware_leaderboard" in cached
            and "demo_agent_strategies" in cached
        ):
            return cached
    if not CHAIN_VALIDATION_PATH.exists():
        _run_module("scripts.validate_manifest_chain")
    state = build_dashboard_state(
        agents_path=AGENTS_PATH,
        leaderboard_path=LEADERBOARD_PATH,
        decisions_path=DECISIONS_PATH,
        paper_round_result_path=ROUND_RESULT_PATH,
        round_manifest_path=MANIFEST_PATH,
        manifest_chain_validation_path=CHAIN_VALIDATION_PATH,
        sdk_demo_result_path=SDK_DEMO_PATH if SDK_DEMO_PATH.exists() else None,
        replay_window_metadata_path=REPLAY_METADATA_PATH if REPLAY_METADATA_PATH.exists() else None,
        replay_decisions_path=REPLAY_DECISIONS_PATH if REPLAY_DECISIONS_PATH.exists() else None,
        replay_orders_path=(REPLAY_RUNS_DIR / "orders_replay_v1.jsonl"),
        replay_fills_path=(REPLAY_RUNS_DIR / "fills_replay_v1.jsonl"),
        replay_leaderboard_path=(REPLAY_RUNS_DIR / "replay_leaderboard_v1.json"),
        replay_round_result_path=(REPLAY_RUNS_DIR / "replay_round_result_v1.json"),
        keeta_anchor_event_path=KEETA_ANCHOR_PATH if KEETA_ANCHOR_PATH.exists() else None,
        keeta_bridge_dry_run_path=KEETA_BRIDGE_DRY_RUN_PATH if KEETA_BRIDGE_DRY_RUN_PATH.exists() else None,
        keeta_sdk_introspection_path=KEETA_SDK_INTROSPECTION_PATH if KEETA_SDK_INTROSPECTION_PATH.exists() else None,
        keeta_testnet_submit_path=KEETA_TESTNET_SUBMIT_PATH if KEETA_TESTNET_SUBMIT_PATH.exists() else None,
        token_utility_spec_path=TOKEN_SPEC_PATH if TOKEN_SPEC_PATH.exists() else None,
        token_stakes_preview_path=TOKEN_STAKES_PATH if TOKEN_STAKES_PATH.exists() else None,
        tournament_preview_path=TOURNAMENT_PREVIEW_PATH if TOURNAMENT_PREVIEW_PATH.exists() else None,
        reputation_profiles_path=REPUTATION_PROFILES_PATH if REPUTATION_PROFILES_PATH.exists() else None,
    )
    DASHBOARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    DASHBOARD_PATH.write_text(json.dumps(state.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return state.model_dump(mode="json")


@router.get("/dashboard/arena-lobby")
def get_dashboard_arena_lobby() -> dict[str, Any]:
    registration_payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(registration_payload["snapshot"])
    lobby_state = build_arena_lobby_state(registration_snapshot=snapshot)
    return lobby_state.model_dump(mode="json")


@router.get("/dashboard/agent-performance-timeline")
def get_dashboard_agent_performance_timeline() -> dict[str, Any]:
    built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    return built.timeline.model_dump(mode="json")


@router.get("/dashboard/agent-performance-timeline/manifest")
def get_dashboard_agent_performance_timeline_manifest() -> dict[str, Any]:
    built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/agent-performance-scorecards")
def get_dashboard_agent_performance_scorecards() -> dict[str, Any]:
    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    return scorecards_built.model_dump(mode="json")


@router.get("/dashboard/agent-performance-scorecards/manifest")
def get_dashboard_agent_performance_scorecards_manifest() -> dict[str, Any]:
    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    return scorecards_built.manifest.model_dump(mode="json")


@router.get("/dashboard/public-leaderboard")
def get_dashboard_public_leaderboard() -> dict[str, Any]:
    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    leaderboard_built = export_public_leaderboard(
        scorecards=scorecards_built.scorecards,
        source_scorecards_hash=scorecards_built.scorecards_hash,
        leaderboard_path=PUBLIC_LEADERBOARD_PATH,
        manifest_path=PUBLIC_LEADERBOARD_MANIFEST_PATH,
    )
    return leaderboard_built.leaderboard.model_dump(mode="json")


@router.get("/dashboard/public-leaderboard/manifest")
def get_dashboard_public_leaderboard_manifest() -> dict[str, Any]:
    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    leaderboard_built = export_public_leaderboard(
        scorecards=scorecards_built.scorecards,
        source_scorecards_hash=scorecards_built.scorecards_hash,
        leaderboard_path=PUBLIC_LEADERBOARD_PATH,
        manifest_path=PUBLIC_LEADERBOARD_MANIFEST_PATH,
    )
    return leaderboard_built.manifest.model_dump(mode="json")


@router.get("/dashboard/public-agent-profiles")
def get_dashboard_public_agent_profiles() -> dict[str, Any]:
    built = _build_public_agent_profiles_payload()
    return built.model_dump(mode="json")


@router.get("/dashboard/public-agent-profiles/manifest")
def get_dashboard_public_agent_profiles_manifest() -> dict[str, Any]:
    built = _build_public_agent_profiles_payload()
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/public-leaderboard/split")
def get_dashboard_public_leaderboard_split() -> dict[str, Any]:
    registration_payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(registration_payload["snapshot"])

    timeline_built = export_agent_performance_timeline(
        decision_intake_ledger_path=DECISION_INTAKE_LEDGER_PATH,
        demo_account_execution_ledger_path=DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        timeline_path=AGENT_PERFORMANCE_TIMELINE_PATH,
        manifest_path=AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    )
    scorecards_built = export_agent_performance_scorecards(
        timeline=timeline_built.timeline,
        scorecards_path=AGENT_PERFORMANCE_SCORECARDS_PATH,
        manifest_path=AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    )
    leaderboard_built = export_public_leaderboard(
        scorecards=scorecards_built.scorecards.scorecards,
        source_scorecards_hash=scorecards_built.scorecards.scorecards_hash,
        leaderboard_path=PUBLIC_LEADERBOARD_PATH,
        manifest_path=PUBLIC_LEADERBOARD_MANIFEST_PATH,
    )
    split = write_leaderboard_split_artifact(public_leaderboard=leaderboard_built.leaderboard, output_path=LEADERBOARD_SPLIT_PATH)
    payload = split.model_dump(mode="json")
    payload["linked_registration_agent_count"] = len(snapshot.agents)
    return payload


@router.get("/dashboard/public-agent-profiles/{agent_id}")
def get_dashboard_public_agent_profile_by_agent_id(agent_id: str) -> dict[str, Any]:
    built = _build_public_agent_profiles_payload()
    for row in built.profiles:
        if row.agent_id == agent_id:
            return row.model_dump(mode="json")
    raise HTTPException(status_code=404, detail=f"Unknown agent_id: {agent_id}")


@router.get("/dashboard/public-bundle")
def get_dashboard_public_bundle() -> dict[str, Any]:
    built = _build_public_dashboard_bundle_payload()
    return built.bundle.model_dump(mode="json")


@router.get("/dashboard/public-bundle/manifest")
def get_dashboard_public_bundle_manifest() -> dict[str, Any]:
    built = _build_public_dashboard_bundle_payload()
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/frontend-api-contract")
def get_dashboard_frontend_api_contract() -> dict[str, Any]:
    built = export_frontend_api_contract_snapshot(
        snapshot_path=FRONTEND_API_CONTRACT_SNAPSHOT_PATH,
        manifest_path=FRONTEND_API_CONTRACT_MANIFEST_PATH,
    )
    return built.snapshot.model_dump(mode="json")


@router.get("/dashboard/frontend-api-contract/manifest")
def get_dashboard_frontend_api_contract_manifest() -> dict[str, Any]:
    built = export_frontend_api_contract_snapshot(
        snapshot_path=FRONTEND_API_CONTRACT_SNAPSHOT_PATH,
        manifest_path=FRONTEND_API_CONTRACT_MANIFEST_PATH,
    )
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/frontend-page-blueprint")
def get_dashboard_frontend_page_blueprint() -> dict[str, Any]:
    built = export_frontend_page_blueprint(
        blueprint_path=FRONTEND_PAGE_BLUEPRINT_PATH,
        manifest_path=FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH,
    )
    return built.blueprint.model_dump(mode="json")


@router.get("/dashboard/frontend-page-blueprint/manifest")
def get_dashboard_frontend_page_blueprint_manifest() -> dict[str, Any]:
    built = export_frontend_page_blueprint(
        blueprint_path=FRONTEND_PAGE_BLUEPRINT_PATH,
        manifest_path=FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH,
    )
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/frontend-design-system")
def get_dashboard_frontend_design_system() -> dict[str, Any]:
    built = export_frontend_design_system(
        design_system_path=FRONTEND_DESIGN_SYSTEM_PATH,
        manifest_path=FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH,
    )
    return built.design_system.model_dump(mode="json")


@router.get("/dashboard/frontend-design-system/manifest")
def get_dashboard_frontend_design_system_manifest() -> dict[str, Any]:
    built = export_frontend_design_system(
        design_system_path=FRONTEND_DESIGN_SYSTEM_PATH,
        manifest_path=FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH,
    )
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/frontend-build-prompt-pack")
def get_dashboard_frontend_build_prompt_pack() -> dict[str, Any]:
    built = export_frontend_build_prompt_pack(
        prompt_pack_path=FRONTEND_BUILD_PROMPT_PACK_PATH,
        manifest_path=FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH,
    )
    return built.prompt_pack.model_dump(mode="json")


@router.get("/dashboard/frontend-build-prompt-pack/manifest")
def get_dashboard_frontend_build_prompt_pack_manifest() -> dict[str, Any]:
    built = export_frontend_build_prompt_pack(
        prompt_pack_path=FRONTEND_BUILD_PROMPT_PACK_PATH,
        manifest_path=FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH,
    )
    return built.manifest.model_dump(mode="json")


@router.get("/dashboard/proof-anchor-panel")
def get_dashboard_proof_anchor_panel() -> dict[str, Any]:
    built = run_proof_anchor_dashboard_panel_demo(
        panel_path=PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
        manifest_path=PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH,
    )
    return built["panel"]


@router.get("/dashboard/proof-anchor-panel/manifest")
def get_dashboard_proof_anchor_panel_manifest() -> dict[str, Any]:
    built = run_proof_anchor_dashboard_panel_demo(
        panel_path=PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
        manifest_path=PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-anchor/payload")
def get_proof_keeta_set_info_anchor_payload() -> dict[str, Any]:
    built = run_keeta_set_info_anchor_demo(
        payload_path=KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH,
        manifest_path=KEETA_SET_INFO_ANCHOR_MANIFEST_PATH,
    )
    return built["payload"]


@router.get("/proof/keeta-set-info-anchor/manifest")
def get_proof_keeta_set_info_anchor_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_anchor_demo(
        payload_path=KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH,
        manifest_path=KEETA_SET_INFO_ANCHOR_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-submit-plan")
def get_proof_keeta_set_info_submit_plan() -> dict[str, Any]:
    built = run_keeta_set_info_submit_planner_demo(
        submit_plan_path=KEETA_SET_INFO_SUBMIT_PLAN_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH,
    )
    return built["submit_plan"]


@router.get("/proof/keeta-set-info-submit-plan/manifest")
def get_proof_keeta_set_info_submit_plan_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_submit_planner_demo(
        submit_plan_path=KEETA_SET_INFO_SUBMIT_PLAN_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-submit-readiness-gate")
def get_proof_keeta_set_info_submit_readiness_gate() -> dict[str, Any]:
    built = run_keeta_set_info_submit_readiness_gate_demo(
        readiness_gate_path=KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH,
    )
    return built["readiness_gate"]


@router.get("/proof/keeta-set-info-submit-readiness-gate/manifest")
def get_proof_keeta_set_info_submit_readiness_gate_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_submit_readiness_gate_demo(
        readiness_gate_path=KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-submit-dry-run")
def get_proof_keeta_set_info_submit_dry_run() -> dict[str, Any]:
    built = run_keeta_set_info_submit_dry_run_demo(
        dry_run_path=KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH,
    )
    return built["dry_run"]


@router.get("/proof/keeta-set-info-submit-dry-run/manifest")
def get_proof_keeta_set_info_submit_dry_run_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_submit_dry_run_demo(
        dry_run_path=KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-submit-approval")
def get_proof_keeta_set_info_submit_approval() -> dict[str, Any]:
    built = run_keeta_set_info_submit_approval_demo(
        artifact_path=KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH,
    )
    return built["artifact"]


@router.get("/proof/keeta-set-info-submit-approval/manifest")
def get_proof_keeta_set_info_submit_approval_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_submit_approval_demo(
        artifact_path=KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH,
        manifest_path=KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-testnet-submit-sandbox/status")
def get_proof_keeta_testnet_submit_sandbox_status() -> dict[str, Any]:
    built = run_keeta_testnet_submit_sandbox_demo(
        result_path=KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH,
        attempt_submit=False,
    )
    return built["result"]


@router.get("/proof/keeta-testnet-submit-sandbox/manifest")
def get_proof_keeta_testnet_submit_sandbox_manifest() -> dict[str, Any]:
    built = run_keeta_testnet_submit_sandbox_demo(
        result_path=KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH,
        attempt_submit=False,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-sdk-call-shape")
def get_proof_keeta_set_info_sdk_call_shape() -> dict[str, Any]:
    built = run_keeta_set_info_sdk_call_shape_demo(
        call_shape_path=KEETA_SET_INFO_SDK_CALL_SHAPE_PATH,
        manifest_path=KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH,
    )
    return built["call_shape"]


@router.get("/proof/keeta-set-info-sdk-call-shape/manifest")
def get_proof_keeta_set_info_sdk_call_shape_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_sdk_call_shape_demo(
        call_shape_path=KEETA_SET_INFO_SDK_CALL_SHAPE_PATH,
        manifest_path=KEETA_SET_INFO_SDK_CALL_SHAPE_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-set-info-account-info-fixture")
def get_proof_keeta_set_info_account_info_fixture() -> dict[str, Any]:
    built = run_keeta_set_info_account_info_fixture_demo(
        fixture_path=KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH,
        manifest_path=KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH,
    )
    return built["fixture"]


@router.get("/proof/keeta-set-info-account-info-fixture/manifest")
def get_proof_keeta_set_info_account_info_fixture_manifest() -> dict[str, Any]:
    built = run_keeta_set_info_account_info_fixture_demo(
        fixture_path=KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_PATH,
        manifest_path=KEETA_SET_INFO_ACCOUNT_INFO_FIXTURE_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-testnet-submit-payload-wiring")
def get_proof_keeta_testnet_submit_payload_wiring() -> dict[str, Any]:
    built = run_keeta_testnet_submit_payload_wiring_demo(
        wiring_path=KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH,
    )
    return built["wiring"]


@router.get("/proof/keeta-testnet-submit-payload-wiring/manifest")
def get_proof_keeta_testnet_submit_payload_wiring_manifest() -> dict[str, Any]:
    built = run_keeta_testnet_submit_payload_wiring_demo(
        wiring_path=KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_PAYLOAD_WIRING_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-testnet-submit-runbook")
def get_proof_keeta_testnet_submit_runbook() -> dict[str, Any]:
    built = run_keeta_testnet_submit_runbook_demo(
        runbook_path=KEETA_TESTNET_SUBMIT_RUNBOOK_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH,
    )
    return built["runbook"]


@router.get("/proof/keeta-testnet-submit-runbook/manifest")
def get_proof_keeta_testnet_submit_runbook_manifest() -> dict[str, Any]:
    built = run_keeta_testnet_submit_runbook_demo(
        runbook_path=KEETA_TESTNET_SUBMIT_RUNBOOK_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_RUNBOOK_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-testnet-submit-preflight-snapshot")
def get_proof_keeta_testnet_submit_preflight_snapshot() -> dict[str, Any]:
    built = run_keeta_testnet_submit_preflight_snapshot_demo(
        preflight_snapshot_path=KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH,
    )
    return built["snapshot"]


@router.get("/proof/keeta-testnet-submit-preflight-snapshot/manifest")
def get_proof_keeta_testnet_submit_preflight_snapshot_manifest() -> dict[str, Any]:
    built = run_keeta_testnet_submit_preflight_snapshot_demo(
        preflight_snapshot_path=KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH,
        manifest_path=KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/keeta-testnet-manual-submit-executor/status")
def get_proof_keeta_testnet_manual_submit_executor_status() -> dict[str, Any]:
    built = run_keeta_testnet_manual_submit_executor_demo(
        attempt_submit=False,
        result_path=KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH,
        manifest_path=KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH,
    )
    return built["result"]


@router.get("/proof/keeta-testnet-manual-submit-executor/manifest")
def get_proof_keeta_testnet_manual_submit_executor_manifest() -> dict[str, Any]:
    built = run_keeta_testnet_manual_submit_executor_demo(
        attempt_submit=False,
        result_path=KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH,
        manifest_path=KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/proof/anchor-governance-bundle")
def get_proof_anchor_governance_bundle() -> dict[str, Any]:
    built = run_proof_anchor_governance_bundle_demo(
        bundle_path=PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH,
        manifest_path=PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH,
    )
    return built["bundle"]


@router.get("/proof/anchor-governance-bundle/manifest")
def get_proof_anchor_governance_bundle_manifest() -> dict[str, Any]:
    built = run_proof_anchor_governance_bundle_demo(
        bundle_path=PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH,
        manifest_path=PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH,
    )
    return built["manifest"]


@router.get("/replay-window/latest")
def get_replay_window_latest() -> dict[str, Any]:
    if not REPLAY_METADATA_PATH.exists():
        raise HTTPException(status_code=404, detail="Replay window metadata not found. Build replay window first.")
    metadata = json.loads(REPLAY_METADATA_PATH.read_text(encoding="utf-8"))
    rows = read_jsonl(REPLAY_WINDOW_PATH)
    return {"metadata": metadata, "row_count": len(rows)}


@router.post("/replay-window/build")
def post_replay_window_build(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    args = [
        "--rows",
        str(int(payload.get("rows", 100))),
        "--start-index",
        str(int(payload.get("start_index", 0))),
        "--symbol",
        str(payload.get("symbol", "BTCUSDT")),
    ]
    result = run_internal_demo_script_only(repo_root=ROOT, module="scripts.build_replay_window", args=args)
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.post("/replay/submit-sample-decisions")
def post_replay_submit_sample_decisions(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    rows = int(payload.get("rows", 20))
    result = run_internal_demo_script_only(
        repo_root=ROOT,
        module="scripts.submit_replay_sample_decisions",
        args=["--rows", str(rows)],
    )
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.post("/replay/run-round")
def post_replay_run_round() -> dict[str, Any]:
    return run_round_direct(mode="replay")


@router.post("/replay/build-leaderboard")
def post_replay_build_leaderboard() -> dict[str, Any]:
    payload = build_leaderboard_direct(mode="replay")
    lb_path = REPLAY_RUNS_DIR / "replay_leaderboard_v1.json"
    if lb_path.exists():
        leaderboard = json.loads(lb_path.read_text(encoding="utf-8"))
        top_row = (leaderboard.get("rows") or [None])[0]
        log_activity_event(
            event_type="replay_agent_scored",
            agent_id=(top_row or {}).get("agent_id"),
            label="Replay leaderboard rebuilt from deterministic replay run.",
            details={
                "leaderboard_rows": len(leaderboard.get("rows") or []),
                "top_agent_id": (top_row or {}).get("agent_id"),
                "top_score": (top_row or {}).get("score"),
            },
        )
    return payload


@router.get("/replay/summary")
def get_replay_summary() -> dict[str, Any]:
    replay_meta = json.loads(REPLAY_METADATA_PATH.read_text(encoding="utf-8")) if REPLAY_METADATA_PATH.exists() else {}
    replay_decisions = len(read_jsonl(REPLAY_DECISIONS_PATH))
    orders_path = REPLAY_RUNS_DIR / "orders_replay_v1.jsonl"
    fills_path = REPLAY_RUNS_DIR / "fills_replay_v1.jsonl"
    snaps_path = REPLAY_RUNS_DIR / "account_snapshots_replay_v1.jsonl"
    result_path = REPLAY_RUNS_DIR / "replay_round_result_v1.json"
    leaderboard_path = REPLAY_RUNS_DIR / "replay_leaderboard_v1.json"
    result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    lb = json.loads(leaderboard_path.read_text(encoding="utf-8")) if leaderboard_path.exists() else {}
    return {
        "status": "OK",
        "replay_rows": replay_meta.get("row_count_written", 0),
        "replay_decisions": replay_decisions,
        "replay_orders": len(read_jsonl(orders_path)),
        "replay_fills": len(read_jsonl(fills_path)),
        "replay_snapshots": len(read_jsonl(snaps_path)),
        "replay_leaderboard_rows": len(lb.get("rows", [])) if lb else 0,
        "replay_round_id": result.get("round_id"),
        "replay_first_ts": replay_meta.get("first_base_ts"),
        "replay_last_ts": replay_meta.get("last_base_ts"),
    }


@router.post("/keeta/build-anchor-event")
def post_keeta_build_anchor_event(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    args: list[str] = []
    if "environment" in payload:
        args += ["--environment", str(payload["environment"])]
    if "anchor_type" in payload:
        args += ["--anchor-type", str(payload["anchor_type"])]
    result = run_internal_demo_script_only(repo_root=ROOT, module="scripts.build_keeta_anchor_event", args=args)
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.get("/keeta/anchor-event/latest")
def get_keeta_anchor_event_latest() -> dict[str, Any]:
    if not KEETA_ANCHOR_PATH.exists():
        raise HTTPException(status_code=404, detail="Keeta anchor event not found. Build anchor event first.")
    return json.loads(KEETA_ANCHOR_PATH.read_text(encoding="utf-8"))


@router.post("/keeta/bridge/dry-run")
def post_keeta_bridge_dry_run() -> dict[str, Any]:
    try:
        return run_keeta_bridge_dry_run()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/keeta/bridge/dry-run/latest")
def get_keeta_bridge_dry_run_latest() -> dict[str, Any]:
    if not KEETA_BRIDGE_DRY_RUN_PATH.exists():
        raise HTTPException(status_code=404, detail="Keeta bridge dry-run artifact not found. Run dry-run first.")
    return json.loads(KEETA_BRIDGE_DRY_RUN_PATH.read_text(encoding="utf-8"))


@router.get("/keeta/sdk/introspection/latest")
def get_keeta_sdk_introspection_latest() -> dict[str, Any]:
    if not KEETA_SDK_INTROSPECTION_PATH.exists():
        raise HTTPException(status_code=404, detail="Keeta SDK introspection artifact not found. Run npm run introspect first.")
    return json.loads(KEETA_SDK_INTROSPECTION_PATH.read_text(encoding="utf-8"))


@router.post("/token/build-utility-spec")
def post_token_build_utility_spec() -> dict[str, Any]:
    result = run_internal_demo_script_only(repo_root=ROOT, module="scripts.build_token_utility_spec")
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.get("/token/utility-spec/latest")
def get_token_utility_spec_latest() -> dict[str, Any]:
    if not TOKEN_SPEC_PATH.exists():
        raise HTTPException(status_code=404, detail="Token utility spec not found. Build spec first.")
    return json.loads(TOKEN_SPEC_PATH.read_text(encoding="utf-8"))


@router.get("/token/stakes/preview")
def get_token_stakes_preview() -> dict[str, Any]:
    if not TOKEN_STAKES_PATH.exists():
        raise HTTPException(status_code=404, detail="Token stakes preview not found. Build token spec first.")
    return json.loads(TOKEN_STAKES_PATH.read_text(encoding="utf-8"))


@router.post("/tournaments/build-preview")
def post_tournaments_build_preview() -> dict[str, Any]:
    result = run_internal_demo_script_only(repo_root=ROOT, module="scripts.build_tournament_preview")
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.get("/tournaments/preview/latest")
def get_tournaments_preview_latest() -> dict[str, Any]:
    if not TOURNAMENT_PREVIEW_PATH.exists():
        raise HTTPException(status_code=404, detail="Tournament preview not found. Build preview first.")
    return json.loads(TOURNAMENT_PREVIEW_PATH.read_text(encoding="utf-8"))


@router.post("/reputation/build-profiles")
def post_reputation_build_profiles() -> dict[str, Any]:
    result = run_internal_demo_script_only(repo_root=ROOT, module="scripts.build_reputation_profiles")
    if not result.ok:
        raise HTTPException(status_code=502, detail=result.__dict__)
    return result.parsed_json or {"status": "OK", "raw_stdout": result.stdout}


@router.get("/reputation/profiles/latest")
def get_reputation_profiles_latest() -> dict[str, Any]:
    if not REPUTATION_PROFILES_PATH.exists():
        raise HTTPException(status_code=404, detail="Reputation profiles not found. Build profiles first.")
    return json.loads(REPUTATION_PROFILES_PATH.read_text(encoding="utf-8"))


@router.get("/reputation/agents/{agent_id}")
def get_reputation_agent(agent_id: str) -> dict[str, Any]:
    if not REPUTATION_PROFILES_PATH.exists():
        raise HTTPException(status_code=404, detail="Reputation profiles not found. Build profiles first.")
    payload = json.loads(REPUTATION_PROFILES_PATH.read_text(encoding="utf-8"))
    for row in payload.get("profiles", []):
        if row.get("agent_id") == agent_id:
            return row
    raise HTTPException(status_code=404, detail=f"Unknown agent_id in reputation profiles: {agent_id}")
