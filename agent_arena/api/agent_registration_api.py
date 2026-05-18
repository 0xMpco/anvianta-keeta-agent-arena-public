from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRequestV1
from agent_arena.contracts.agent_connection_v1 import AgentHandshakeRequestV1
from agent_arena.contracts.decision_execution_router_v1 import (
    DecisionExecutionModeV1,
    DecisionExecutionRouteRequestV1,
    DecisionExecutionRouteResultV1,
)
from agent_arena.contracts.demo_account_execution_adapter_v1 import (
    DemoAccountExecutionModeV1,
    DemoAccountExecutionRequestV1,
    DemoAccountExecutionResultV1,
)
from agent_arena.contracts.demo_account_v1 import DemoAccountRiskConfigV1
from agent_arena.contracts.agent_registration_v1 import (
    AgentArenaEnrollmentV1,
    AgentCapabilityV1,
    AgentConnectionConfigV1,
    EnrollmentStatusV1,
    AgentProfileV1,
    AgentRegistrationSnapshotV1,
    AgentRuntimeTypeV1,
    ArenaTypeV1,
    HumanOwnerV1,
)
from agent_arena.registration.agent_decision_submission import submit_agent_decision
from agent_arena.registration.agent_connection import perform_agent_handshake
from agent_arena.registration.decision_execution_router import (
    DEFAULT_DECISION_EXECUTION_ROUTER_MANIFEST_PATH,
    build_execution_router_manifest,
    route_decision_submission_record,
)
from agent_arena.paper.demo_account_arena_v2 import DemoAccountArenaV2Engine
from agent_arena.paper.demo_account_execution_adapter import (
    DEFAULT_DEMO_ACCOUNT_EXECUTION_ADAPTER_MANIFEST_PATH,
    build_demo_account_execution_manifest,
    execute_demo_account_decision_local_simulation,
)
from agent_arena.paper.demo_account_execution_ledger import (
    DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_MANIFEST_PATH,
    DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
    append_demo_account_execution_entry,
    build_demo_account_execution_ledger_manifest,
    read_demo_account_execution_ledger,
)
from agent_arena.registration.decision_intake_ledger import (
    DEFAULT_DECISION_INTAKE_LEDGER_MANIFEST_PATH,
    DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    append_decision_intake_entry,
    build_decision_intake_manifest,
    read_decision_intake_ledger,
)
from agent_arena.registration.agent_registration import AgentRegistrationService
from agent_arena.registration.agent_runtime_adapters import build_agent_runtime_adapter_catalog
from agent_arena.identity.registry import PublicKeyRegistry


router = APIRouter(prefix="/registration", tags=["registration"])


class CreateOwnerRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    team_name: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateAgentRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str = Field(min_length=3, max_length=128)
    owner_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    runtime_type: AgentRuntimeTypeV1
    supported_arena_types: list[ArenaTypeV1] = Field(min_length=1)
    capabilities: list[AgentCapabilityV1] = Field(default_factory=list)
    connection_config: AgentConnectionConfigV1
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateEnrollmentRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    arena_type: ArenaTypeV1
    metadata: dict[str, Any] = Field(default_factory=dict)


class DecisionExecutionRouterDryRunRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_record: dict[str, Any]
    mode: DecisionExecutionModeV1 = DecisionExecutionModeV1.DRY_RUN
    metadata: dict[str, Any] = Field(default_factory=dict)


@dataclass
class _RegistrationApiStore:
    service: AgentRegistrationService
    ts_counter: int
    decision_submissions: list[dict[str, Any]]
    decision_ledger_enabled: bool
    decision_ledger_path: Path
    decision_ledger_manifest_path: Path
    decision_execution_router_manifest_path: Path
    decision_execution_routes: list[dict[str, Any]]
    demo_account_execution_manifest_path: Path
    demo_account_execution_results: list[dict[str, Any]]
    demo_account_engine: DemoAccountArenaV2Engine
    demo_account_execution_ledger_enabled: bool
    demo_account_execution_ledger_path: Path
    demo_account_execution_ledger_manifest_path: Path
    trust_boundary_mode: str
    public_key_registry: PublicKeyRegistry


_STORE: _RegistrationApiStore | None = None
_BASE_TS = datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC)


def _env_enabled(name: str, *, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _env_path(name: str, *, default: Path) -> Path:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return Path(raw.strip())


def _new_store() -> _RegistrationApiStore:
    base_risk = DemoAccountRiskConfigV1(
        initial_balance=Decimal("10000"),
        fee_bps=0.0,
        slippage_bps=0.0,
        max_exposure_notional=Decimal("50000"),
        max_drawdown_pct=0.5,
        allowed_markets=["BTCUSDT", "ETHUSDT"],
        episode_start=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC),
        episode_end=datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC),
        allow_negative_cash=False,
        max_actions_per_episode=10000,
    )
    return _RegistrationApiStore(
        service=AgentRegistrationService(),
        ts_counter=0,
        decision_submissions=[],
        decision_ledger_enabled=_env_enabled("AGENT_ARENA_DECISION_LEDGER_ENABLED", default=True),
        decision_ledger_path=_env_path("AGENT_ARENA_DECISION_LEDGER_PATH", default=DEFAULT_DECISION_INTAKE_LEDGER_PATH),
        decision_ledger_manifest_path=_env_path(
            "AGENT_ARENA_DECISION_LEDGER_MANIFEST_PATH",
            default=DEFAULT_DECISION_INTAKE_LEDGER_MANIFEST_PATH,
        ),
        decision_execution_router_manifest_path=_env_path(
            "AGENT_ARENA_DECISION_EXECUTION_ROUTER_MANIFEST_PATH",
            default=DEFAULT_DECISION_EXECUTION_ROUTER_MANIFEST_PATH,
        ),
        decision_execution_routes=[],
        demo_account_execution_manifest_path=_env_path(
            "AGENT_ARENA_DEMO_ACCOUNT_EXECUTION_MANIFEST_PATH",
            default=DEFAULT_DEMO_ACCOUNT_EXECUTION_ADAPTER_MANIFEST_PATH,
        ),
        demo_account_execution_results=[],
        demo_account_engine=DemoAccountArenaV2Engine(
            risk_config_by_agent={
                "agent_openclaw_demo": base_risk,
                "agent_hermes_demo": base_risk,
            }
        ),
        demo_account_execution_ledger_enabled=_env_enabled("AGENT_ARENA_DEMO_ACCOUNT_EXECUTION_LEDGER_ENABLED", default=True),
        demo_account_execution_ledger_path=_env_path(
            "AGENT_ARENA_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH",
            default=DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
        ),
        demo_account_execution_ledger_manifest_path=_env_path(
            "AGENT_ARENA_DEMO_ACCOUNT_EXECUTION_LEDGER_MANIFEST_PATH",
            default=DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_MANIFEST_PATH,
        ),
        trust_boundary_mode=os.getenv("AGENT_ARENA_REGISTRATION_DECISION_TRUST_MODE", "demo").strip().lower(),
        public_key_registry=PublicKeyRegistry(
            _env_path(
                "AGENT_ARENA_PUBLIC_KEY_REGISTRY_PATH",
                default=Path(__file__).resolve().parents[2] / "runtime" / "identity" / "public_key_registry_v1.json",
            )
        ),
    )


def _store() -> _RegistrationApiStore:
    global _STORE
    if _STORE is None:
        _STORE = _new_store()
    return _STORE


def _next_ts() -> datetime:
    st = _store()
    st.ts_counter += 1
    return _BASE_TS + timedelta(seconds=st.ts_counter)


def _current_ts() -> datetime:
    st = _store()
    return _BASE_TS + timedelta(seconds=st.ts_counter)


def reset_registration_demo_store() -> None:
    global _STORE
    _STORE = _new_store()


def configure_registration_decision_ledger(
    *,
    enabled: bool | None = None,
    ledger_path: Path | None = None,
    manifest_path: Path | None = None,
) -> None:
    st = _store()
    if enabled is not None:
        st.decision_ledger_enabled = enabled
    if ledger_path is not None:
        st.decision_ledger_path = ledger_path
    if manifest_path is not None:
        st.decision_ledger_manifest_path = manifest_path


def configure_registration_decision_execution_router(
    *,
    manifest_path: Path | None = None,
) -> None:
    st = _store()
    if manifest_path is not None:
        st.decision_execution_router_manifest_path = manifest_path


def configure_registration_demo_account_execution_adapter(
    *,
    manifest_path: Path | None = None,
) -> None:
    st = _store()
    if manifest_path is not None:
        st.demo_account_execution_manifest_path = manifest_path


def configure_demo_account_execution_ledger(
    *,
    enabled: bool | None = None,
    ledger_path: Path | None = None,
    manifest_path: Path | None = None,
) -> None:
    st = _store()
    if enabled is not None:
        st.demo_account_execution_ledger_enabled = enabled
    if ledger_path is not None:
        st.demo_account_execution_ledger_path = ledger_path
    if manifest_path is not None:
        st.demo_account_execution_ledger_manifest_path = manifest_path


def _agents_for_handshake() -> dict[str, AgentProfileV1]:
    st = _store()
    if st.service.agents:
        return st.service.agents
    snapshot = _registration_snapshot_for_fallback()
    return {agent.agent_id: agent for agent in snapshot.agents}


def _registration_snapshot_for_fallback() -> AgentRegistrationSnapshotV1:
    from scripts.run_agent_registration_demo import run_agent_registration_demo

    payload = run_agent_registration_demo()
    return AgentRegistrationSnapshotV1.model_validate(payload["snapshot"])


def _agents_and_enrollments_for_decisions() -> tuple[dict[str, AgentProfileV1], dict[str, AgentArenaEnrollmentV1]]:
    st = _store()
    if st.service.agents and st.service.enrollments:
        return st.service.agents, {row.enrollment_id: row for row in st.service.enrollments}
    snapshot = _registration_snapshot_for_fallback()
    agents = {agent.agent_id: agent for agent in snapshot.agents}
    enrollments = {row.enrollment_id: row for row in snapshot.enrollments}
    return agents, enrollments


@router.get("/arena-types")
def get_arena_types() -> dict[str, Any]:
    rows = [item.value for item in ArenaTypeV1]
    return {"count": len(rows), "arena_types": rows}


@router.get("/runtime-types")
def get_runtime_types() -> dict[str, Any]:
    rows = [item.value for item in AgentRuntimeTypeV1]
    return {"count": len(rows), "runtime_types": rows}


@router.get("/runtime-adapters")
def get_runtime_adapters() -> dict[str, Any]:
    catalog = build_agent_runtime_adapter_catalog()
    return catalog.model_dump(mode="json")


@router.post("/owners")
def create_owner(payload: CreateOwnerRequestV1) -> dict[str, Any]:
    st = _store()
    if payload.owner_id in st.service.owners:
        raise HTTPException(status_code=409, detail=f"owner_id already exists: {payload.owner_id}")
    owner = HumanOwnerV1(
        owner_id=payload.owner_id,
        display_name=payload.display_name,
        team_name=payload.team_name,
        created_at=_next_ts(),
        metadata=payload.metadata,
    )
    st.service.add_owner(owner)
    return owner.model_dump(mode="json")


@router.post("/agents")
def create_agent(payload: CreateAgentRequestV1) -> dict[str, Any]:
    st = _store()
    if payload.agent_id in st.service.agents:
        raise HTTPException(status_code=409, detail=f"agent_id already exists: {payload.agent_id}")
    if payload.owner_id not in st.service.owners:
        raise HTTPException(status_code=400, detail=f"unknown owner_id: {payload.owner_id}")

    agent = AgentProfileV1(
        agent_id=payload.agent_id,
        owner_id=payload.owner_id,
        display_name=payload.display_name,
        runtime_type=payload.runtime_type,
        supported_arena_types=payload.supported_arena_types,
        capabilities=payload.capabilities,
        connection_config=payload.connection_config,
        created_at=_next_ts(),
        metadata=payload.metadata,
    )
    st.service.add_agent(agent)
    return agent.model_dump(mode="json")


@router.post("/enrollments")
def create_enrollment(payload: CreateEnrollmentRequestV1) -> dict[str, Any]:
    st = _store()
    enrollment = st.service.request_enrollment(
        owner_id=payload.owner_id,
        agent_id=payload.agent_id,
        arena_type=payload.arena_type,
        ts=_next_ts(),
        metadata=payload.metadata,
    )
    return {
        "accepted": enrollment.status != EnrollmentStatusV1.REJECTED,
        "enrollment": enrollment.model_dump(mode="json"),
    }


@router.post("/handshake")
def post_handshake(payload: AgentHandshakeRequestV1) -> dict[str, Any]:
    response = perform_agent_handshake(
        request=payload,
        agents_by_id=_agents_for_handshake(),
        issued_at=_next_ts(),
    )
    return response.model_dump(mode="json")


@router.post("/decisions")
def post_registration_decision(payload: AgentDecisionSubmissionRequestV1) -> dict[str, Any]:
    st = _store()
    external_mode = st.trust_boundary_mode == "restricted"
    agents_by_id, enrollments_by_id = _agents_and_enrollments_for_decisions()
    response = submit_agent_decision(
        request=payload,
        agents_by_id=agents_by_id,
        enrollments_by_id=enrollments_by_id,
        created_at=_next_ts(),
        public_key_registry=st.public_key_registry,
        trust_boundary_external_mode=external_mode,
        allow_legacy_unsigned_demo_only=not external_mode,
    )
    st.decision_submissions.append(response.model_dump(mode="json"))
    if st.decision_ledger_enabled:
        rejection_reason = None
        if not response.accepted and response.validation_errors:
            rejection_reason = response.validation_errors[0].message
        append_decision_intake_entry(
            submission_record=response.record,
            source="api",
            rejection_reason=rejection_reason,
            metadata={
                "accepted": response.accepted,
                "intake_channel": "registration_api",
                "validation_error_codes": [err.code for err in response.validation_errors],
            },
            created_at=response.record.created_at,
            ledger_path=st.decision_ledger_path,
        )
        build_decision_intake_manifest(
            ledger_path=st.decision_ledger_path,
            manifest_path=st.decision_ledger_manifest_path,
            generated_at=response.record.created_at,
        )
    return response.model_dump(mode="json")


@router.get("/decisions")
def list_registration_decisions() -> dict[str, Any]:
    rows = list(_store().decision_submissions)
    return {"count": len(rows), "decisions": rows}


@router.get("/decision-ledger")
def get_registration_decision_ledger() -> dict[str, Any]:
    st = _store()
    entries = read_decision_intake_ledger(ledger_path=st.decision_ledger_path)
    return {
        "count": len(entries),
        "ledger_path": str(st.decision_ledger_path),
        "entries": [row.model_dump(mode="json") for row in entries],
    }


@router.get("/decision-ledger/manifest")
def get_registration_decision_ledger_manifest() -> dict[str, Any]:
    st = _store()
    manifest = build_decision_intake_manifest(
        ledger_path=st.decision_ledger_path,
        manifest_path=st.decision_ledger_manifest_path,
        generated_at=_current_ts(),
    )
    return manifest.model_dump(mode="json")


@router.post("/decision-execution-router/dry-run")
def post_registration_decision_execution_router_dry_run(payload: DecisionExecutionRouterDryRunRequestV1) -> dict[str, Any]:
    st = _store()
    route_request = DecisionExecutionRouteRequestV1(
        submission_record=payload.submission_record,
        mode=DecisionExecutionModeV1.DRY_RUN,
        requested_at=_next_ts(),
        metadata={
            **payload.metadata,
            "requested_mode": payload.mode.value,
            "effective_mode": DecisionExecutionModeV1.DRY_RUN.value,
        },
    )
    result = route_decision_submission_record(request=route_request)
    st.decision_execution_routes.append(result.model_dump(mode="json"))
    return result.model_dump(mode="json")


@router.get("/decision-execution-router/manifest")
def get_registration_decision_execution_router_manifest() -> dict[str, Any]:
    st = _store()
    results = [DecisionExecutionRouteResultV1.model_validate(row) for row in st.decision_execution_routes]
    manifest = build_execution_router_manifest(
        results=results,
        mode=DecisionExecutionModeV1.DRY_RUN,
        generated_at=_current_ts(),
        manifest_path=st.decision_execution_router_manifest_path,
        metadata={"route_history_source": "registration_api_memory"},
    )
    return manifest.model_dump(mode="json")


@router.post("/demo-account-execution/local-simulation")
def post_registration_demo_account_execution_local_simulation(payload: DemoAccountExecutionRequestV1) -> dict[str, Any]:
    st = _store()
    if payload.mode != DemoAccountExecutionModeV1.LOCAL_SIMULATION:
        raise HTTPException(status_code=400, detail="Endpoint supports LOCAL_SIMULATION mode only.")

    result = execute_demo_account_decision_local_simulation(
        request=payload,
        engine=st.demo_account_engine,
    )
    st.demo_account_execution_results.append(result.model_dump(mode="json"))
    if st.demo_account_execution_ledger_enabled:
        rejection_reason = result.reason if result.status.value in {"REJECTED", "EXECUTION_DISABLED"} else None
        append_demo_account_execution_entry(
            execution_result=result,
            source="api",
            rejection_reason=rejection_reason,
            metadata={
                "accepted": result.accepted,
                "execution_mode": result.mode.value,
                "execution_status": result.status.value,
                "enrollment_id": payload.submission_record.enrollment_id,
            },
            created_at=result.requested_at,
            ledger_path=st.demo_account_execution_ledger_path,
        )
        build_demo_account_execution_ledger_manifest(
            ledger_path=st.demo_account_execution_ledger_path,
            manifest_path=st.demo_account_execution_ledger_manifest_path,
            generated_at=result.requested_at,
        )
    return result.model_dump(mode="json")


@router.get("/demo-account-execution/manifest")
def get_registration_demo_account_execution_manifest() -> dict[str, Any]:
    st = _store()
    results = [DemoAccountExecutionResultV1.model_validate(row) for row in st.demo_account_execution_results]
    manifest = build_demo_account_execution_manifest(
        results=results,
        generated_at=_current_ts(),
        manifest_path=st.demo_account_execution_manifest_path,
        metadata={"source": "registration_api_memory"},
    )
    return manifest.model_dump(mode="json")


@router.get("/demo-account-execution-ledger")
def get_registration_demo_account_execution_ledger() -> dict[str, Any]:
    st = _store()
    entries = read_demo_account_execution_ledger(ledger_path=st.demo_account_execution_ledger_path)
    return {
        "count": len(entries),
        "ledger_path": str(st.demo_account_execution_ledger_path),
        "entries": [row.model_dump(mode="json") for row in entries],
    }


@router.get("/demo-account-execution-ledger/manifest")
def get_registration_demo_account_execution_ledger_manifest() -> dict[str, Any]:
    st = _store()
    manifest = build_demo_account_execution_ledger_manifest(
        ledger_path=st.demo_account_execution_ledger_path,
        manifest_path=st.demo_account_execution_ledger_manifest_path,
        generated_at=_current_ts(),
    )
    return manifest.model_dump(mode="json")


@router.get("/owners")
def list_owners() -> dict[str, Any]:
    st = _store()
    owners = [st.service.owners[key].model_dump(mode="json") for key in sorted(st.service.owners.keys())]
    return {"count": len(owners), "owners": owners}


@router.get("/agents")
def list_agents() -> dict[str, Any]:
    st = _store()
    agents = [st.service.agents[key].model_dump(mode="json") for key in sorted(st.service.agents.keys())]
    return {"count": len(agents), "agents": agents}


@router.get("/enrollments")
def list_enrollments() -> dict[str, Any]:
    st = _store()
    rows = sorted(st.service.enrollments, key=lambda item: item.enrollment_id)
    enrollments = [item.model_dump(mode="json") for item in rows]
    return {"count": len(enrollments), "enrollments": enrollments}


@router.get("/snapshot")
def get_registration_snapshot() -> dict[str, Any]:
    st = _store()
    snapshot = AgentRegistrationSnapshotV1(
        generated_at=_current_ts(),
        owners=[st.service.owners[key] for key in sorted(st.service.owners.keys())],
        agents=[st.service.agents[key] for key in sorted(st.service.agents.keys())],
        enrollments=sorted(st.service.enrollments, key=lambda item: item.enrollment_id),
        summary={
            "owner_count": len(st.service.owners),
            "agent_count": len(st.service.agents),
            "enrollment_count": len(st.service.enrollments),
            "accepted_enrollments": len([x for x in st.service.enrollments if x.status != EnrollmentStatusV1.REJECTED]),
            "rejected_enrollments": len([x for x in st.service.enrollments if x.status == EnrollmentStatusV1.REJECTED]),
        },
    )
    return snapshot.model_dump(mode="json")
