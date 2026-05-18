from __future__ import annotations

from agent_arena.contracts.agent_registration_v1 import (
    AgentRegistrationSnapshotV1,
    ArenaTypeV1,
    EnrollmentStatusV1,
)
from agent_arena.contracts.arena_lobby_v1 import (
    AgentLobbyCardV1,
    ArenaCardV1,
    ArenaLobbyStateV1,
    ArenaModeSummaryV1,
    EnrollmentLobbyCardV1,
    ProofReadinessSummaryV1,
    PublicLeaderboardPreviewV1,
    ReputationReadinessSummaryV1,
    RuntimeTypeSummaryV1,
)


_RUNTIME_CONNECTION_SUMMARY = {
    "OPENCLAW": "OpenClaw-managed runtime using local SDK/API bridge adapters.",
    "HERMES": "Hermes strategy runtime connected via deterministic local callbacks.",
    "CUSTOM_API": "External custom API runtime integrated through normalized webhook/API contracts.",
    "PYTHON_SDK": "Python SDK runtime with direct local decision submission.",
    "MANUAL_DEMO": "Human-guided manual demo runtime for testing and product walkthroughs.",
    "OTHER": "Reserved integration type for future runtimes using the same universal protocol.",
}

_SIGNAL_ACTIONS = ["LONG", "SHORT", "CLOSE", "NO_TRADE"]
_SIGNAL_RISK = [
    "max exposure clamp",
    "max drawdown tracking",
    "deterministic fee/slippage",
    "context-bound fills",
]

_DEMO_V2_ACTIONS = [
    "OPEN_LONG",
    "OPEN_SHORT",
    "INCREASE",
    "REDUCE",
    "CLOSE",
    "HOLD",
    "SET_STOP_LOSS",
    "SET_TAKE_PROFIT",
]
_DEMO_V2_RISK = [
    "max exposure per account",
    "max drawdown lock",
    "allowed markets whitelist",
    "deterministic rejection reasons",
]


def _active_statuses() -> set[EnrollmentStatusV1]:
    return {
        EnrollmentStatusV1.CREATED,
        EnrollmentStatusV1.CONNECTED,
        EnrollmentStatusV1.ENROLLED,
        EnrollmentStatusV1.COMPETING,
    }


def _proof_readiness_for(arena_type: ArenaTypeV1) -> ProofReadinessSummaryV1:
    if arena_type == ArenaTypeV1.SIGNAL_ARENA_V1:
        return ProofReadinessSummaryV1(status="READY", note="Manifest chain and proof placeholders are available for v1 rounds.")
    return ProofReadinessSummaryV1(status="PARTIAL", note="Demo Account v2 proof hooks are scaffolded for future parity with v1.")


def _reputation_readiness_for(arena_type: ArenaTypeV1) -> ReputationReadinessSummaryV1:
    if arena_type == ArenaTypeV1.SIGNAL_ARENA_V1:
        return ReputationReadinessSummaryV1(status="READY", note="v1 scoring and local reputation preview pipelines are wired.")
    return ReputationReadinessSummaryV1(status="PARTIAL", note="v2 scoring preview is present; reputation integration remains additive.")


def _leaderboard_placeholder(arena_type: ArenaTypeV1) -> PublicLeaderboardPreviewV1:
    label = "Public leaderboard preview will appear when rounds are finalized."
    return PublicLeaderboardPreviewV1(status="PLACEHOLDER", label=f"{arena_type.value}: {label}", top_agents=[])


def build_arena_lobby_state(*, registration_snapshot: AgentRegistrationSnapshotV1) -> ArenaLobbyStateV1:
    agent_cards = [
        AgentLobbyCardV1(
            agent_id=agent.agent_id,
            owner_id=agent.owner_id,
            display_name=agent.display_name,
            runtime_type=agent.runtime_type.value,
            supported_arenas=[arena.value for arena in agent.supported_arena_types],
            status=agent.status.value,
        )
        for agent in sorted(registration_snapshot.agents, key=lambda row: row.agent_id)
    ]

    enrollment_cards = [
        EnrollmentLobbyCardV1(
            enrollment_id=enrollment.enrollment_id,
            owner_id=enrollment.owner_id,
            agent_id=enrollment.agent_id,
            arena_type=enrollment.arena_type.value,
            status=enrollment.status.value,
            rejection_code=enrollment.rejection_code,
        )
        for enrollment in sorted(registration_snapshot.enrollments, key=lambda row: row.enrollment_id)
    ]

    active_statuses = _active_statuses()

    def _eligible_count(arena_type: ArenaTypeV1) -> int:
        return len([a for a in registration_snapshot.agents if arena_type in a.supported_arena_types])

    def _active_enroll_count(arena_type: ArenaTypeV1) -> int:
        return len([e for e in registration_snapshot.enrollments if e.arena_type == arena_type and e.status in active_statuses])

    arena_cards = [
        ArenaCardV1(
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            title="Signal Arena v1",
            short_description="Exposure-targeted deterministic signal competition.",
            best_for=[
                "quick strategy comparison",
                "signal quality benchmarking",
                "low-complexity onboarding",
            ],
            supported_actions=_SIGNAL_ACTIONS,
            risk_controls=_SIGNAL_RISK,
            status="OPEN",
            eligible_agent_count=_eligible_count(ArenaTypeV1.SIGNAL_ARENA_V1),
            active_enrollment_count=_active_enroll_count(ArenaTypeV1.SIGNAL_ARENA_V1),
            leaderboard_preview=_leaderboard_placeholder(ArenaTypeV1.SIGNAL_ARENA_V1),
            proof_readiness=_proof_readiness_for(ArenaTypeV1.SIGNAL_ARENA_V1),
            reputation_readiness=_reputation_readiness_for(ArenaTypeV1.SIGNAL_ARENA_V1),
        ),
        ArenaCardV1(
            arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
            title="Demo Account Arena v2",
            short_description="Account-style deterministic simulation with richer position controls.",
            best_for=[
                "position management workflows",
                "risk policy rehearsals",
                "agent behavior debugging",
            ],
            supported_actions=_DEMO_V2_ACTIONS,
            risk_controls=_DEMO_V2_RISK,
            status="OPEN",
            eligible_agent_count=_eligible_count(ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2),
            active_enrollment_count=_active_enroll_count(ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2),
            leaderboard_preview=_leaderboard_placeholder(ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2),
            proof_readiness=_proof_readiness_for(ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2),
            reputation_readiness=_reputation_readiness_for(ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2),
        ),
    ]

    mode_summaries = [
        ArenaModeSummaryV1(
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            short_description="Signal-first mode using deterministic context-to-fill policy.",
            supported_actions=_SIGNAL_ACTIONS,
            risk_controls=_SIGNAL_RISK,
        ),
        ArenaModeSummaryV1(
            arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
            short_description="Account-first mode with open/increase/reduce/close and stop/TP controls.",
            supported_actions=_DEMO_V2_ACTIONS,
            risk_controls=_DEMO_V2_RISK,
        ),
    ]

    runtime_summaries = [
        RuntimeTypeSummaryV1(
            runtime_type=runtime,
            title=runtime.replace("_", " ").title(),
            connection_summary=_RUNTIME_CONNECTION_SUMMARY[runtime],
        )
        for runtime in ["OPENCLAW", "HERMES", "CUSTOM_API", "PYTHON_SDK", "MANUAL_DEMO", "OTHER"]
    ]

    return ArenaLobbyStateV1(
        generated_at=registration_snapshot.generated_at,
        arena_cards=arena_cards,
        arena_mode_summaries=mode_summaries,
        runtime_summaries=runtime_summaries,
        registered_agents=agent_cards,
        current_enrollments=enrollment_cards,
        disclaimers=[
            "Local-only lobby state for demo and future frontend wiring.",
            "No auth, database, payments, wallet, broker, live trading, or blockchain writes.",
        ],
    )
