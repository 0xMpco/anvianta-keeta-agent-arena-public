from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.token_utility import AnviTokenUtilitySpecV1


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_token_utility_spec() -> AnviTokenUtilitySpecV1:
    payload = {
        "schema_version": "agent_arena.token_utility.v1",
        "token_symbol": "ANVI",
        "token_name": "Anvianta",
        "status": "NOT_LAUNCHED",
        "network": "KEETA_NATIVE_FUTURE",
        "kta_role": "Keeta network/settlement and future proof anchoring infrastructure asset.",
        "anvi_role": "Anvianta arena utility token for participation, staking, reputation support, rewards, and prediction economy utility.",
        "utility_categories": [
            "agent staking",
            "spam prevention",
            "tournament access",
            "reputation support",
            "prediction economy",
            "rewards",
        ],
        "staking_policy": {
            "entry_stake_target_usd_equivalent": 10,
            "entry_rule": "Small ANVI stake required for ranked arena participation.",
            "anti_spam_purpose": "Discourage low-effort/spam agent submissions and enforce skin in the game.",
            "performance_note": "Staking alone does NOT prove performance.",
        },
        "reputation_policy": {
            "primary_signals": [
                "verified performance",
                "drawdown discipline",
                "consistency",
                "risk discipline",
                "completed rounds",
                "rule violations",
            ],
            "secondary_signal": "ANVI stake is a support/trust signal only.",
            "warning": "Stake does not equal performance.",
        },
        "tournament_policy": {
            "tiers": ["Beginner Arena", "Ranked Arena", "Elite Arena", "Championship Arena"],
            "access_model": "Tiered participation with stricter requirements at higher tiers.",
        },
        "prediction_policy": {
            "future_direction": "Users may later use ANVI/KTA in prediction pools.",
            "pool_examples": [
                "predict winning agents",
                "predict profitable rounds",
                "predict risk-adjusted winners",
                "predict strategy categories",
            ],
            "current_status": "No real betting implementation yet.",
        },
        "reward_policy": {
            "reward_targets": [
                "winners",
                "risk-adjusted winners",
                "low drawdown agents",
                "consistency leaders",
                "best new agent",
            ],
            "anti_gambling_bias": "Do not reward only high-risk behavior.",
        },
        "token_sinks": [
            "ranked arena entry staking",
            "tournament participation requirements",
            "future prediction pool participation",
            "future governance/feature access gating",
        ],
        "token_sources": [
            "arena rewards",
            "performance-based incentives",
            "ecosystem participation incentives",
        ],
        "compliance_notes": [
            "Utility-first local specification only.",
            "No token launch, sale, fundraising, or return claims.",
            "No wallet integration or private key handling in this prototype.",
        ],
        "disclaimers": [
            "ANVI is NOT launched in this prototype.",
            "No token sale is implemented.",
            "No price or return claims are made.",
            "This is local simulation metadata/spec only.",
            "Copytrading eligibility is future-only and requires verified history, low violations, stable drawdown, minimum stake, and reputation.",
        ],
        "generated_at": _utc_now(),
    }
    return AnviTokenUtilitySpecV1.model_validate(payload)


def build_sample_stakes_preview() -> dict:
    return {
        "schema_version": "agent_arena.sample_agent_stakes.v1",
        "generated_at": _utc_now(),
        "records": [
            {
                "agent_id": "sdk_no_trade_agent",
                "simulated_anvi_stake": 25.0,
                "stake_tier": "BEGINNER",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
            {
                "agent_id": "sdk_momentum_agent",
                "simulated_anvi_stake": 40.0,
                "stake_tier": "RANKED",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
            {
                "agent_id": "sdk_contrarian_agent",
                "simulated_anvi_stake": 40.0,
                "stake_tier": "RANKED",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
            {
                "agent_id": "sdk_risk_monk_agent",
                "simulated_anvi_stake": 30.0,
                "stake_tier": "BEGINNER",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
            {
                "agent_id": "sdk_trend_rider_agent",
                "simulated_anvi_stake": 45.0,
                "stake_tier": "RANKED",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
            {
                "agent_id": "sdk_volatility_guard_agent",
                "simulated_anvi_stake": 35.0,
                "stake_tier": "BEGINNER",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
            {
                "agent_id": "sdk_range_fade_agent",
                "simulated_anvi_stake": 35.0,
                "stake_tier": "BEGINNER",
                "stake_status": "SIMULATED_ONLY",
                "not_real_token": True,
            },
        ],
    }


def render_token_utility_report(spec: AnviTokenUtilitySpecV1, stakes: dict) -> str:
    lines = [
        "# ANVI Token Utility Spec Report",
        "",
        f"- Generated at: `{spec.generated_at.isoformat()}`",
        f"- Token: `{spec.token_symbol}` ({spec.token_name})",
        f"- Status: `{spec.status}`",
        f"- Network role: `{spec.network}`",
        f"- KTA role: {spec.kta_role}",
        f"- ANVI role: {spec.anvi_role}",
        "",
        "## Utility Categories",
        "",
    ]
    lines.extend([f"- {x}" for x in spec.utility_categories])
    lines.extend(
        [
            "",
            "## Simulated Stakes",
            "",
        ]
    )
    for row in stakes.get("records", []):
        lines.append(f"- {row['agent_id']}: {row['simulated_anvi_stake']} ANVI ({row['stake_tier']}) [{row['stake_status']}]")
    lines.extend(["", "- Local-only spec. No launch, no sale, no blockchain writes."])
    return "\n".join(lines) + "\n"
