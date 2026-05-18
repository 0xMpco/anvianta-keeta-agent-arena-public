from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import mean
from typing import Any

from agent_arena.contracts.demo_trading_account_v1 import DemoTradingActionRequest, DemoTradingRiskLimits
from agent_arena.contracts.demo_trading_tournament_v1 import (
    DemoTradingTournament,
    DemoTradingTournamentAgentResult,
    DemoTradingTournamentLeaderboardEntry,
    DemoTradingTournamentRound,
    DemoTradingTournamentSummary,
)
from agent_arena.demo_trading.account_engine import DemoTradingAccountEngine
from agent_arena.kernel.artifact_hashing import canonical_json_hash


def _d(value: Decimal | int | float | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


_Q = Decimal("0.00000001")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_Q, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class DemoTradingRoundPlan:
    round_id: str
    round_index: int
    started_at: datetime
    ended_at: datetime
    price_fixtures: dict[str, dict[datetime, Decimal]]
    action_sequence_by_agent: dict[str, list[DemoTradingActionRequest]]


@dataclass(frozen=True)
class DemoTradingTournamentRun:
    tournament: DemoTradingTournament
    rounds: list[DemoTradingTournamentRound]
    results: list[DemoTradingTournamentAgentResult]
    leaderboard: list[DemoTradingTournamentLeaderboardEntry]
    summary: DemoTradingTournamentSummary


class DemoTradingTournamentEngine:
    """Deterministic local tournament engine over isolated demo trading accounts."""

    def __init__(
        self,
        *,
        tournament_id: str,
        tournament_name: str,
        risk_limits_by_agent: dict[str, DemoTradingRiskLimits],
        round_plans: list[DemoTradingRoundPlan],
    ) -> None:
        self._tournament_id = tournament_id
        self._tournament_name = tournament_name
        self._risk_limits_by_agent = dict(risk_limits_by_agent)
        self._round_plans = sorted(round_plans, key=lambda row: (row.round_index, row.round_id))

        self._result_sequence = 0
        self._last_result_hash: str | None = None

    def run(self, *, generated_at: datetime) -> DemoTradingTournamentRun:
        self._result_sequence = 0
        self._last_result_hash = None

        tournament = DemoTradingTournament(
            tournament_id=self._tournament_id,
            tournament_name=self._tournament_name,
            agent_ids=sorted(self._risk_limits_by_agent.keys()),
            round_count=len(self._round_plans),
            generated_at=generated_at,
            deterministic_mode=True,
            no_network_calls=True,
            no_live_trading=True,
        )

        rounds: list[DemoTradingTournamentRound] = []
        results: list[DemoTradingTournamentAgentResult] = []
        cumulative: dict[str, dict[str, Decimal | int | float | bool | list[Decimal]]] = {
            agent_id: {
                "score": _d(0),
                "equity": _d(0),
                "realized": _d(0),
                "violations": 0,
                "worst_drawdown": 0.0,
                "rounds": 0,
                "disqualified": False,
                "consistency_values": [],
            }
            for agent_id in sorted(self._risk_limits_by_agent.keys())
        }

        for round_plan in self._round_plans:
            round_contract = DemoTradingTournamentRound(
                tournament_id=self._tournament_id,
                round_id=round_plan.round_id,
                round_index=round_plan.round_index,
                started_at=round_plan.started_at,
                ended_at=round_plan.ended_at,
                markets=sorted(round_plan.price_fixtures.keys()),
                price_fixtures={
                    market: {ts.isoformat(): str(_q(price)) for ts, price in sorted(by_ts.items())}
                    for market, by_ts in sorted(round_plan.price_fixtures.items())
                },
                action_sequence_by_agent={
                    agent_id: [
                        {
                            "action": action.action,
                            "market": action.market,
                            "quantity": (str(action.quantity) if action.quantity is not None else None),
                            "submitted_at": action.submitted_at.isoformat(),
                        }
                        for action in actions
                    ]
                    for agent_id, actions in sorted(round_plan.action_sequence_by_agent.items())
                },
            )
            rounds.append(round_contract)

            engine = DemoTradingAccountEngine(
                risk_limits_by_agent=self._risk_limits_by_agent,
                price_fixtures=round_plan.price_fixtures,
            )
            ordered_actions = self._ordered_round_actions(round_plan.action_sequence_by_agent)
            for action in ordered_actions:
                engine.process_action(request=action)

            for agent_id in sorted(self._risk_limits_by_agent.keys()):
                account = engine.accounts[agent_id]
                consistency = self._consistency_score(engine=engine, agent_id=agent_id, initial_balance=account.risk_limits.initial_balance)
                drawdown_penalty = _q(account.risk_limits.initial_balance * _d(account.drawdown_pct))
                risk_penalty = _q(_d(account.risk_violations) * _d(50))
                base_score = _q(account.equity + account.realized_pnl)
                total_score = _q(base_score + consistency - drawdown_penalty - risk_penalty)
                severe_breach = account.status == "RISK_LOCKED_MAX_DRAWDOWN" or account.risk_violations >= 3
                dq_reason = None
                if severe_breach:
                    dq_reason = "MAX_DRAWDOWN_BREACH" if account.status == "RISK_LOCKED_MAX_DRAWDOWN" else "EXCESSIVE_RISK_VIOLATIONS"
                    total_score = _q(total_score - _d("1000000"))

                self._result_sequence += 1
                result_hash_payload = {
                    "sequence": self._result_sequence,
                    "tournament_id": self._tournament_id,
                    "round_id": round_plan.round_id,
                    "agent_id": agent_id,
                    "equity": str(account.equity),
                    "realized_pnl": str(account.realized_pnl),
                    "max_drawdown_pct": account.drawdown_pct,
                    "risk_violations": account.risk_violations,
                    "consistency_score": str(consistency),
                    "total_score": str(total_score),
                    "disqualified": severe_breach,
                    "previous_result_hash": self._last_result_hash,
                }
                result_hash = canonical_json_hash(result_hash_payload)
                result = DemoTradingTournamentAgentResult(
                    tournament_id=self._tournament_id,
                    round_id=round_plan.round_id,
                    round_index=round_plan.round_index,
                    agent_id=agent_id,
                    account_id=account.account_id,
                    final_equity=_q(account.equity),
                    realized_pnl=_q(account.realized_pnl),
                    max_drawdown_pct=account.drawdown_pct,
                    risk_violations=account.risk_violations,
                    consistency_score=consistency,
                    drawdown_penalty=drawdown_penalty,
                    risk_penalty=risk_penalty,
                    base_score=base_score,
                    total_score=total_score,
                    disqualified=severe_breach,
                    disqualification_reason=dq_reason,
                    result_sequence_number=self._result_sequence,
                    previous_result_hash=self._last_result_hash,
                    result_hash=result_hash,
                )
                self._last_result_hash = result_hash
                results.append(result)

                row = cumulative[agent_id]
                row["score"] = _q(_d(row["score"]) + total_score)
                row["equity"] = _q(_d(row["equity"]) + account.equity)
                row["realized"] = _q(_d(row["realized"]) + account.realized_pnl)
                row["violations"] = int(row["violations"]) + account.risk_violations
                row["worst_drawdown"] = max(float(row["worst_drawdown"]), account.drawdown_pct)
                row["rounds"] = int(row["rounds"]) + 1
                row["disqualified"] = bool(row["disqualified"]) or severe_breach
                cast_consistency = row["consistency_values"]
                assert isinstance(cast_consistency, list)
                cast_consistency.append(consistency)

        leaderboard = self._build_leaderboard(cumulative)
        summary = DemoTradingTournamentSummary(
            tournament_id=self._tournament_id,
            generated_at=generated_at,
            rounds_processed=len(rounds),
            agent_count=len(cumulative),
            winner_agent_id=leaderboard[0].agent_id,
            winner_score=leaderboard[0].cumulative_score,
            disqualified_agents=[row.agent_id for row in leaderboard if row.disqualified],
            result_count=len(results),
            leaderboard_count=len(leaderboard),
            deterministic_mode=True,
            no_keeta_calls=True,
            no_network_calls=True,
            no_live_trading=True,
        )
        return DemoTradingTournamentRun(
            tournament=tournament,
            rounds=rounds,
            results=results,
            leaderboard=leaderboard,
            summary=summary,
        )

    def export_artifacts(self, *, run: DemoTradingTournamentRun, output_dir: Path) -> dict[str, str]:
        output_dir.mkdir(parents=True, exist_ok=True)
        paths = {
            "tournament": output_dir / "demo_trading_tournament.json",
            "rounds": output_dir / "demo_trading_tournament_rounds.json",
            "results": output_dir / "demo_trading_tournament_results.json",
            "leaderboard": output_dir / "demo_trading_tournament_leaderboard.json",
            "summary": output_dir / "demo_trading_tournament_summary.json",
        }
        self._write_json(paths["tournament"], run.tournament.model_dump(mode="json"))
        self._write_json(paths["rounds"], [row.model_dump(mode="json") for row in run.rounds])
        self._write_json(paths["results"], [row.model_dump(mode="json") for row in run.results])
        self._write_json(paths["leaderboard"], [row.model_dump(mode="json") for row in run.leaderboard])
        self._write_json(paths["summary"], run.summary.model_dump(mode="json"))
        return {name: str(path) for name, path in paths.items()}

    def _ordered_round_actions(
        self, action_sequence_by_agent: dict[str, list[DemoTradingActionRequest]]
    ) -> list[DemoTradingActionRequest]:
        ordered: list[tuple[int, DemoTradingActionRequest]] = []
        for agent_id in sorted(action_sequence_by_agent.keys()):
            for idx, action in enumerate(action_sequence_by_agent[agent_id]):
                ordered.append((idx, action))
        ordered.sort(
            key=lambda row: (
                row[1].submitted_at,
                row[0],
                row[1].agent_id,
                row[1].action,
                row[1].market,
            )
        )
        return [row[1] for row in ordered]

    def _consistency_score(
        self, *, engine: DemoTradingAccountEngine, agent_id: str, initial_balance: Decimal
    ) -> Decimal:
        equities = [row.equity for row in engine.snapshots if row.agent_id == agent_id]
        if len(equities) < 2:
            return _d("10.00000000")
        swings: list[Decimal] = []
        for idx in range(1, len(equities)):
            delta = abs(equities[idx] - equities[idx - 1])
            swings.append(delta / initial_balance if initial_balance > _d(0) else _d(1))
        avg_swing = _d(mean([float(s) for s in swings])) if swings else _d(0)
        score = _d(10) - (avg_swing * _d(100))
        if score < _d(0):
            score = _d(0)
        return _q(score)

    def _build_leaderboard(
        self, cumulative: dict[str, dict[str, Decimal | int | float | bool | list[Decimal]]]
    ) -> list[DemoTradingTournamentLeaderboardEntry]:
        unsorted: list[DemoTradingTournamentLeaderboardEntry] = []
        for agent_id in sorted(cumulative.keys()):
            row = cumulative[agent_id]
            values = row["consistency_values"]
            assert isinstance(values, list)
            avg_consistency = _q(_d(0)) if not values else _q(sum(values, _d(0)) / _d(len(values)))
            unsorted.append(
                DemoTradingTournamentLeaderboardEntry(
                    tournament_id=self._tournament_id,
                    rank=1,
                    agent_id=agent_id,
                    rounds_completed=int(row["rounds"]),
                    cumulative_score=_q(_d(row["score"])),
                    cumulative_final_equity=_q(_d(row["equity"])),
                    cumulative_realized_pnl=_q(_d(row["realized"])),
                    cumulative_risk_violations=int(row["violations"]),
                    worst_drawdown_pct=float(row["worst_drawdown"]),
                    consistency_score=avg_consistency,
                    disqualified=bool(row["disqualified"]),
                )
            )
        ordered = sorted(
            unsorted,
            key=lambda item: (
                item.disqualified,
                -item.cumulative_score,
                -item.cumulative_final_equity,
                -item.cumulative_realized_pnl,
                item.agent_id,
            ),
        )
        ranked: list[DemoTradingTournamentLeaderboardEntry] = []
        for idx, item in enumerate(ordered, start=1):
            ranked.append(item.model_copy(update={"rank": idx}))
        return ranked

    def _write_json(self, path: Path, payload: Any) -> None:
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
