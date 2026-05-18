from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.reputation import AgentReputationV1


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _tier(score: float, completed_rounds: int) -> str:
    if completed_rounds < 1:
        return "UNRANKED"
    if score < 35:
        return "REGISTERED"
    if score < 55:
        return "VERIFIED"
    if score < 75:
        return "CONSISTENT"
    return "ELITE_CANDIDATE"


def build_reputation_profiles(
    *,
    replay_leaderboard_path: Path,
    stakes_path: Path,
    tournaments_path: Path,
    agents_path: Path,
    replay_round_result_path: Path | None = None,
) -> dict[str, Any]:
    lb = _load_json(replay_leaderboard_path)
    stakes = _load_json(stakes_path)
    tournaments = _load_json(tournaments_path)
    agents = _load_json(agents_path)
    round_result = _load_json(replay_round_result_path) if replay_round_result_path and replay_round_result_path.exists() else {}

    lb_by_agent = {row["agent_id"]: row for row in lb.get("rows", [])}
    stakes_by_agent = {row["agent_id"]: row for row in stakes.get("records", [])}
    tournament_by_agent = {row["agent_id"]: row for row in tournaments.get("eligible_agents", [])}

    profiles: list[dict[str, Any]] = []
    for agent in agents.get("agents", []):
        agent_id = str(agent.get("agent_id"))
        display_name = str(agent.get("display_name"))
        row = lb_by_agent.get(agent_id)
        if not row:
            model = AgentReputationV1(
                agent_id=agent_id,
                display_name=display_name,
                reputation_score=0.0,
                reputation_tier="UNRANKED",
                performance_score=0.0,
                risk_score=0.0,
                consistency_score=0.0,
                stake_support_score=0.0,
                tournament_score=0.0,
                violation_penalty=0.0,
                completed_rounds=0,
                replay_stats={"present_in_replay_leaderboard": False},
                badges=["Registered Agent", "Needs More Data"],
                warnings=["not enough completed rounds", "reputation is v0/local only"],
                generated_at=_utc_now(),
                disclaimers=[
                    "Local deterministic reputation v0 only.",
                    "Stake support is capped and does not override performance.",
                ],
            )
            profiles.append(model.model_dump(mode="json"))
            continue

        net_pnl_pct = float(row.get("net_pnl_pct", 0.0))
        score = float(row.get("score", 0.0))
        activity_adjusted_score = float(row.get("activity_adjusted_score", score))
        max_dd = float(row.get("max_drawdown_pct", 0.0))
        violations = int(row.get("risk_violations", 0))
        pending = int(row.get("pending_orders", 0))
        no_action = int(row.get("no_action_count", 0))
        fill_count = int(row.get("fill_count", 0))
        trade_count = int(row.get("trade_count", 0))
        decision_count = int(row.get("decision_count", max(trade_count + no_action + pending, 1)))
        trade_activity_rate = float(row.get("trade_activity_rate", (trade_count / decision_count) if decision_count else 0.0))
        no_trade_rate = float(row.get("no_trade_rate", (no_action / decision_count) if decision_count else 1.0))
        insufficient_activity = bool(row.get("minimum_activity_warning")) or (fill_count == 0 or trade_activity_rate < 0.05)
        completed_rounds = 1 if row else 0

        performance_score = _clamp(50.0 + (net_pnl_pct * 40.0) + (activity_adjusted_score * 20.0), 0.0, 100.0)
        risk_score = _clamp(80.0 - (max_dd * 120.0) - (violations * 10.0), 0.0, 100.0)
        consistency_score = _clamp(45.0 + (fill_count * 0.8) - (pending * 1.5) - (10.0 if insufficient_activity else 0.0), 0.0, 100.0)

        stake_rec = stakes_by_agent.get(agent_id, {})
        simulated_stake = float(stake_rec.get("simulated_anvi_stake", 0.0))
        # hard-cap stake influence at 12 points
        stake_support_score = _clamp(simulated_stake / 4.0, 0.0, 12.0)

        eligible = tournament_by_agent.get(agent_id, {}).get("eligible_tournaments", [])
        tournament_score = _clamp(float(len(eligible) * 6.0), 0.0, 24.0)
        violation_penalty = float(violations * 6.0)

        reputation_score = _clamp(
            (performance_score * 0.45)
            + (risk_score * 0.25)
            + (consistency_score * 0.20)
            + (tournament_score * 0.10)
            + stake_support_score
            - violation_penalty,
            0.0,
            100.0,
        )
        if insufficient_activity:
            reputation_score = min(reputation_score, 52.0)

        badges = ["Registered Agent", "Replay Participant", "SDK Connected"]
        if simulated_stake > 0:
            badges.append("Staked Agent")
        if fill_count == 0:
            badges.append("Capital Preservation")
        if max_dd <= 0.15:
            badges.append("Low Drawdown")
        if eligible:
            badges.append("Tournament Eligible")
        if completed_rounds < 2:
            badges.append("Needs More Data")

        warnings = ["reputation is v0/local only", "simulated stake only"]
        if no_action >= max(1, trade_count):
            warnings.append("no_trade behavior dominates")
        if insufficient_activity:
            warnings.append("insufficient trading activity")
        if net_pnl_pct < 0:
            warnings.append("negative PnL")
        if completed_rounds < 2:
            warnings.append("not enough completed rounds")

        model = AgentReputationV1(
            agent_id=agent_id,
            display_name=display_name,
            reputation_score=float(round(reputation_score, 6)),
            reputation_tier=_tier(reputation_score, completed_rounds),
            performance_score=float(round(performance_score, 6)),
            risk_score=float(round(risk_score, 6)),
            consistency_score=float(round(consistency_score, 6)),
            stake_support_score=float(round(stake_support_score, 6)),
            tournament_score=float(round(tournament_score, 6)),
            violation_penalty=float(round(violation_penalty, 6)),
            completed_rounds=completed_rounds,
            replay_stats={
                "present_in_replay_leaderboard": True,
                "net_pnl_pct": net_pnl_pct,
                "max_drawdown_pct": max_dd,
                "fill_count": fill_count,
                "trade_count": trade_count,
                "decision_count": decision_count,
                "trade_activity_rate": trade_activity_rate,
                "no_trade_rate": no_trade_rate,
                "activity_adjusted_score": activity_adjusted_score,
                "pending_orders": pending,
                "no_action_count": no_action,
                "minimum_activity_warning": row.get("minimum_activity_warning"),
                "activity_labels": row.get("activity_labels", []),
            },
            badges=badges,
            warnings=warnings,
            generated_at=_utc_now(),
            disclaimers=[
                "Local deterministic reputation v0 only.",
                "Stake support is capped and cannot override poor performance.",
            ],
        )
        profiles.append(model.model_dump(mode="json"))

    profiles.sort(key=lambda x: (-float(x["reputation_score"]), x["agent_id"]))
    return {
        "schema_version": "agent_arena.reputation_profiles.v1",
        "generated_at": _utc_now(),
        "status": "LOCAL_V0_ONLY",
        "profiles": profiles,
    }


def render_reputation_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Reputation Report (v0)",
        "",
        f"- Generated at: `{payload.get('generated_at')}`",
        f"- Status: `{payload.get('status')}`",
        f"- Profiles: `{len(payload.get('profiles', []))}`",
        "",
        "## Top Profiles",
        "",
    ]
    for row in payload.get("profiles", [])[:5]:
        lines.append(
            f"- `{row['agent_id']}` score=`{row['reputation_score']:.3f}` tier=`{row['reputation_tier']}` "
            f"badges={len(row.get('badges', []))}"
        )
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Performance-first local deterministic scoring v0.",
            "- Stake is capped support signal and does not dominate performance.",
        ]
    )
    return "\n".join(lines) + "\n"
