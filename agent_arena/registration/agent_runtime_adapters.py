from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_registration_v1 import AgentRuntimeTypeV1, ArenaTypeV1
from agent_arena.contracts.agent_runtime_adapter_v1 import (
    AgentRuntimeAdapterCatalogV1,
    AgentRuntimeAdapterSpecV1,
    AgentRuntimeCallbackModeV1,
    AgentRuntimeConnectionModeV1,
    AgentRuntimeDecisionSubmitModeV1,
    RuntimeDecisionShapeSummaryV1,
    RuntimeFutureIntegrationNoteV1,
    RuntimeHandshakeRequirementV1,
    RuntimeLimitationV1,
)


def _dt() -> datetime:
    return datetime(2026, 5, 8, 12, 0, 0, tzinfo=UTC)


def _base_limits() -> list[RuntimeLimitationV1]:
    return [
        RuntimeLimitationV1(title="Local Only", detail="Adapter spec is local-only and deterministic in this phase."),
        RuntimeLimitationV1(title="No Real Auth", detail="No credentials, secret generation, or production authentication flows."),
        RuntimeLimitationV1(title="No Live Trading", detail="No broker, wallet, payment, or blockchain execution paths."),
    ]


def build_agent_runtime_adapter_catalog() -> AgentRuntimeAdapterCatalogV1:
    specs = [
        AgentRuntimeAdapterSpecV1(
            runtime_type=AgentRuntimeTypeV1.OPENCLAW,
            display_name="OpenClaw Runtime Adapter",
            short_description="Spec for OpenClaw runtime connection through local API/SDK handshake flow.",
            connection_modes=[AgentRuntimeConnectionModeV1.LOCAL_API, AgentRuntimeConnectionModeV1.LOCAL_SDK],
            callback_modes=[AgentRuntimeCallbackModeV1.POLL, AgentRuntimeCallbackModeV1.WEBHOOK],
            supported_protocol_versions=["v1"],
            supported_arena_types=[ArenaTypeV1.SIGNAL_ARENA_V1, ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2],
            handshake_requirement=RuntimeHandshakeRequirementV1(required=True, reason="Runtime identity must be validated before arena operations."),
            decision_submit_modes=[AgentRuntimeDecisionSubmitModeV1.SDK_SUBMIT_DECISION, AgentRuntimeDecisionSubmitModeV1.API_POST_DECISION],
            expected_payload_summary=RuntimeDecisionShapeSummaryV1(
                summary="Submits deterministic decision payloads bound to registered agent identity and context.",
                examples=["AgentDecisionV1 for Signal Arena v1", "Demo account action sequence for Arena v2"],
            ),
            current_limitations=_base_limits(),
            future_notes=[RuntimeFutureIntegrationNoteV1(title="Autonomous Operator", detail="Future phase may allow autonomous scheduling and control loops via guarded integration.")],
        ),
        AgentRuntimeAdapterSpecV1(
            runtime_type=AgentRuntimeTypeV1.HERMES,
            display_name="Hermes Runtime Adapter",
            short_description="Spec for Hermes runtime integration using the same universal handshake protocol.",
            connection_modes=[AgentRuntimeConnectionModeV1.LOCAL_API, AgentRuntimeConnectionModeV1.LOCAL_WEBHOOK],
            callback_modes=[AgentRuntimeCallbackModeV1.WEBHOOK, AgentRuntimeCallbackModeV1.POLL],
            supported_protocol_versions=["v1"],
            supported_arena_types=[ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2],
            handshake_requirement=RuntimeHandshakeRequirementV1(required=True, reason="Handshake establishes runtime compatibility and arena permissions."),
            decision_submit_modes=[AgentRuntimeDecisionSubmitModeV1.API_POST_DECISION],
            expected_payload_summary=RuntimeDecisionShapeSummaryV1(
                summary="Posts normalized agent decisions/actions via deterministic local endpoint mappings.",
                examples=["Arena v2 OPEN_LONG/REDUCE/CLOSE action payloads"],
            ),
            current_limitations=_base_limits(),
            future_notes=[RuntimeFutureIntegrationNoteV1(title="Protocol Parity", detail="Future rollout should maintain parity with OpenClaw protocol behavior.")],
        ),
        AgentRuntimeAdapterSpecV1(
            runtime_type=AgentRuntimeTypeV1.CUSTOM_API,
            display_name="Custom API Runtime Adapter",
            short_description="Spec for third-party runtimes integrating through standardized HTTP API contract.",
            connection_modes=[AgentRuntimeConnectionModeV1.LOCAL_API, AgentRuntimeConnectionModeV1.LOCAL_WEBHOOK],
            callback_modes=[AgentRuntimeCallbackModeV1.POLL, AgentRuntimeCallbackModeV1.WEBHOOK],
            supported_protocol_versions=["v1"],
            supported_arena_types=[ArenaTypeV1.SIGNAL_ARENA_V1, ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2],
            handshake_requirement=RuntimeHandshakeRequirementV1(required=True, reason="External runtimes must pass deterministic local handshake before use."),
            decision_submit_modes=[AgentRuntimeDecisionSubmitModeV1.API_POST_DECISION],
            expected_payload_summary=RuntimeDecisionShapeSummaryV1(
                summary="HTTP payloads mapped to existing decision/action contracts with registration-bound identity.",
                examples=["POST /registration/handshake", "POST /decisions or arena action bridge"],
            ),
            current_limitations=_base_limits(),
            future_notes=[RuntimeFutureIntegrationNoteV1(title="Network Hardening", detail="Future phases can add secure transport and production auth layers.")],
        ),
        AgentRuntimeAdapterSpecV1(
            runtime_type=AgentRuntimeTypeV1.PYTHON_SDK,
            display_name="Python SDK Runtime Adapter",
            short_description="Direct Python SDK adapter for local deterministic agent integration.",
            connection_modes=[AgentRuntimeConnectionModeV1.LOCAL_SDK],
            callback_modes=[AgentRuntimeCallbackModeV1.POLL],
            supported_protocol_versions=["v1"],
            supported_arena_types=[ArenaTypeV1.SIGNAL_ARENA_V1, ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2],
            handshake_requirement=RuntimeHandshakeRequirementV1(required=True, reason="SDK clients still use handshake for capability and arena permission checks."),
            decision_submit_modes=[AgentRuntimeDecisionSubmitModeV1.SDK_SUBMIT_DECISION],
            expected_payload_summary=RuntimeDecisionShapeSummaryV1(
                summary="SDK submits typed decision payloads directly against local API/kernel adapters.",
                examples=["ArenaClient.submit_decision", "local handshake then enrollment workflow"],
            ),
            current_limitations=_base_limits(),
            future_notes=[RuntimeFutureIntegrationNoteV1(title="SDK Expansion", detail="Future SDK may include richer streaming/status primitives.")],
        ),
        AgentRuntimeAdapterSpecV1(
            runtime_type=AgentRuntimeTypeV1.MANUAL_DEMO,
            display_name="Manual Demo Runtime Adapter",
            short_description="Manual runtime profile for product demos and deterministic QA walkthroughs.",
            connection_modes=[AgentRuntimeConnectionModeV1.MANUAL],
            callback_modes=[AgentRuntimeCallbackModeV1.MANUAL],
            supported_protocol_versions=["v1"],
            supported_arena_types=[ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2],
            handshake_requirement=RuntimeHandshakeRequirementV1(required=True, reason="Manual agents still declare runtime identity and permitted arenas."),
            decision_submit_modes=[AgentRuntimeDecisionSubmitModeV1.MANUAL_ENTRY],
            expected_payload_summary=RuntimeDecisionShapeSummaryV1(
                summary="Human-entered deterministic demo actions that conform to registered agent contract.",
                examples=["Arena v2 HOLD", "Arena v2 SET_STOP_LOSS"],
            ),
            current_limitations=_base_limits(),
            future_notes=[RuntimeFutureIntegrationNoteV1(title="UI Tooling", detail="Future UI can guide manual testing flows with validation hints.")],
        ),
        AgentRuntimeAdapterSpecV1(
            runtime_type=AgentRuntimeTypeV1.OTHER,
            display_name="Other Runtime Adapter",
            short_description="Placeholder adapter spec for future runtime classes not yet categorized.",
            connection_modes=[AgentRuntimeConnectionModeV1.PLACEHOLDER],
            callback_modes=[AgentRuntimeCallbackModeV1.POLL],
            supported_protocol_versions=["v1"],
            supported_arena_types=[ArenaTypeV1.SIGNAL_ARENA_V1, ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2],
            handshake_requirement=RuntimeHandshakeRequirementV1(required=True, reason="Unknown runtimes must still pass registration and handshake validation."),
            decision_submit_modes=[AgentRuntimeDecisionSubmitModeV1.PLACEHOLDER],
            expected_payload_summary=RuntimeDecisionShapeSummaryV1(
                summary="Placeholder payload expectations; must be mapped to existing contracts before activation.",
                examples=["Handshake + adapter mapping required before runtime enablement"],
            ),
            current_limitations=_base_limits(),
            future_notes=[RuntimeFutureIntegrationNoteV1(title="Classification", detail="Future phase should classify runtime into concrete adapter family.")],
        ),
    ]

    return AgentRuntimeAdapterCatalogV1(
        generated_at=_dt(),
        specs=specs,
        disclaimers=[
            "Spec/config only in this phase. No external runtime calls are executed.",
            "No real auth, secrets, live trading, broker, wallet, payments, or blockchain writes.",
        ],
    )
