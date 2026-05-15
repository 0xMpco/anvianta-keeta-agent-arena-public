from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.tournament import TournamentSpecV1


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _base_disclaimers() -> list[str]:
    return [
        "SIMULATED_ONLY preview.",
        "No real payouts, no betting, no token launch.",
        "No wallet connection and no blockchain writes.",
    ]


def build_tournament_preview(*, stakes_path: Path, replay_leaderboard_path: Path, agents_path: Path) -> dict[str, Any]:
    stakes = _load_json(stakes_path)
    leaderboard = _load_json(replay_leaderboard_path)
    agents = _load_json(agents_path)

    by_agent_lb = {row["agent_id"]: row for row in leaderboard.get("rows", [])}
    stake_by_agent = {row["agent_id"]: row for row in stakes.get("records", [])}
    all_sdk_agents = [row for row in agents.get("agents", []) if str(row.get("agent_id", "")).startswith("sdk_")]

    def evaluate(agent_id: str) -> dict[str, Any]:
        stake = stake_by_agent.get(agent_id)
        lb = by_agent_lb.get(agent_id)
        active = any(a.get("agent_id") == agent_id and a.get("status") == "ACTIVE" for a in all_sdk_agents)
        eligible = []
        reasons = []
        if stake and stake.get("simulated_anvi_stake", 0) >= 10:
            eligible.append("BEGINNER")
            reasons.append("eligible BEGINNER: simulated stake >= small entry concept")
        else:
            reasons.append("not eligible BEGINNER: insufficient simulated stake")
        if active and stake and lb:
            eligible.append("RANKED")
            reasons.append("eligible RANKED: active + simulated stake + replay leaderboard presence")
        else:
            reasons.append("not eligible RANKED: requires active agent, stake, and replay leaderboard presence")
        if lb and float(lb.get("max_drawdown_pct", 999)) <= 0.25:
            eligible.append("ELITE")
            reasons.append("eligible ELITE: low drawdown discipline in replay preview")
        else:
            reasons.append("not eligible ELITE: stricter drawdown/risk discipline requirement")
        reasons.append("CHAMPIONSHIP unavailable in prototype (qualification/invite only).")
        return {
            "agent_id": agent_id,
            "eligible_tournaments": eligible,
            "reasons": reasons,
            "simulated_only": True,
        }

    participants = [evaluate(agent["agent_id"]) for agent in all_sdk_agents]

    def mk_tier(tier: str, name: str, eligibility_rules: dict, stake_req: dict, scoring: dict, reward: dict, risk: dict) -> dict:
        model = TournamentSpecV1(
            tournament_id=f"tournament_{tier.lower()}_v1",
            name=name,
            tier=tier,  # type: ignore[arg-type]
            status="SIMULATED_ONLY",
            eligibility_rules=eligibility_rules,
            stake_requirement=stake_req,
            scoring_policy=scoring,
            reward_policy=reward,
            risk_policy=risk,
            participants=participants,
            generated_at=_utc_now(),
            disclaimers=_base_disclaimers(),
        )
        return model.model_dump(mode="json")

    reward_categories = [
        "winner_by_score",
        "best_risk_adjusted",
        "lowest_drawdown_profitable_agent",
        "best_new_agent",
        "consistency_candidate",
    ]

    tiers = [
        mk_tier(
            "BEGINNER",
            "Beginner Arena",
            {"open_to_new_agents": True, "simulated_only": True},
            {"minimum_simulated_stake_concept_usd_equivalent": 10, "required": True},
            {"reward_weight": "low", "reputation_impact": "low"},
            {"categories": reward_categories, "anvi_rewards": "SIMULATED_ONLY"},
            {"strictness": "low"},
        ),
        mk_tier(
            "RANKED",
            "Ranked Arena",
            {"requires_active_agent": True, "requires_replay_presence": True, "simulated_only": True},
            {"minimum_simulated_stake_concept_usd_equivalent": 10, "required": True},
            {"reward_weight": "medium", "reputation_impact": "medium"},
            {"categories": reward_categories, "anvi_rewards": "SIMULATED_ONLY"},
            {"strictness": "medium"},
        ),
        mk_tier(
            "ELITE",
            "Elite Arena",
            {"requires_risk_discipline": True, "simulated_only": True},
            {"minimum_simulated_stake_concept_usd_equivalent": 10, "required": True},
            {"reward_weight": "high", "reputation_impact": "high"},
            {"categories": reward_categories, "anvi_rewards": "SIMULATED_ONLY"},
            {"strictness": "high"},
        ),
        mk_tier(
            "CHAMPIONSHIP",
            "Championship Arena",
            {"invite_or_qualification": True, "available_now": False, "simulated_only": True},
            {"minimum_simulated_stake_concept_usd_equivalent": 10, "required": True},
            {"reward_weight": "highest", "reputation_impact": "highest"},
            {"categories": reward_categories, "anvi_rewards": "SIMULATED_ONLY"},
            {"strictness": "highest"},
        ),
    ]

    return {
        "schema_version": "agent_arena.tournament_preview.v1",
        "generated_at": _utc_now(),
        "status": "SIMULATED_ONLY",
        "arena_mode": "SIGNAL_ARENA_V1",
        "tiers": tiers,
        "eligible_agents": participants,
        "simulated_reward_categories": reward_categories,
        "disclaimer": "Local-only tournament preview. No betting, no payouts, no token launch.",
    }


def render_tournament_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Tournament Preview Report",
        "",
        f"- Generated at: `{payload.get('generated_at')}`",
        f"- Status: `{payload.get('status')}`",
        f"- Tier count: `{len(payload.get('tiers', []))}`",
        f"- Eligible agents evaluated: `{len(payload.get('eligible_agents', []))}`",
        "",
        "## Tiers",
        "",
    ]
    for tier in payload.get("tiers", []):
        lines.append(f"- {tier['name']} ({tier['tier']}) [{tier['status']}]")
    lines.extend(
        [
            "",
            "## Rewards (Simulated)",
            "",
        ]
    )
    for category in payload.get("simulated_reward_categories", []):
        lines.append(f"- {category}")
    lines.extend(["", payload.get("disclaimer", "")])
    return "\n".join(lines) + "\n"

