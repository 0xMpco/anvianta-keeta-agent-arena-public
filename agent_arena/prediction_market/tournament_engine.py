from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.contracts.prediction_market_v1 import (
    PredictionDecision,
    PredictionMarket,
    PredictionOutcome,
    PredictionSettlement,
)
from agent_arena.contracts.prediction_tournament_v1 import (
    PredictionTournament,
    PredictionTournamentRound,
    TournamentAgentScore,
    TournamentLeaderboardEntry,
    TournamentSummary,
)


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market"
TOURNAMENT_PATH = ARTIFACT_DIR / "prediction_tournament_demo.json"
ROUNDS_PATH = ARTIFACT_DIR / "prediction_tournament_rounds_demo.json"
SCORES_PATH = ARTIFACT_DIR / "prediction_tournament_scores_demo.json"
LEADERBOARD_PATH = ARTIFACT_DIR / "prediction_tournament_leaderboard_demo.json"
SUMMARY_PATH = ARTIFACT_DIR / "prediction_tournament_summary_demo.json"

SCORE_FLOOR = -1_000_000.0


@dataclass
class AgentState:
    cumulative_score: float = 0.0
    confidence_weighted_score_cumulative: float = 0.0
    participation_count: int = 0
    abstain_count: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    streak_current: int = 0
    streak_best: int = 0


def _base_time() -> datetime:
    return datetime(2026, 5, 11, 9, 0, 0, tzinfo=UTC)


def _round_outcomes(round_number: int) -> dict[str, PredictionOutcome]:
    schedules = {
        1: {
            "BTC_UP_5M": "YES",
            "BTC_DOWN_5M": "YES",
            "ETH_UP_5M": "YES",
            "ETH_DOWN_5M": "YES",
        },
        2: {
            "BTC_UP_5M": "NO",
            "BTC_DOWN_5M": "NO",
            "ETH_UP_5M": "YES",
            "ETH_DOWN_5M": "NO",
        },
        3: {
            "BTC_UP_5M": "YES",
            "BTC_DOWN_5M": "NO",
            "ETH_UP_5M": "NO",
            "ETH_DOWN_5M": "YES",
        },
    }
    return schedules[round_number]


def build_tournament_markets_for_round(round_number: int, start_time: datetime) -> list[PredictionMarket]:
    round_outcomes = _round_outcomes(round_number)
    market_order = ["BTC_UP_5M", "BTC_DOWN_5M", "ETH_UP_5M", "ETH_DOWN_5M"]
    open_map = {
        "BTC_UP_5M": 100_000.0,
        "BTC_DOWN_5M": 100_200.0,
        "ETH_UP_5M": 5_000.0,
        "ETH_DOWN_5M": 5_050.0,
    }

    markets: list[PredictionMarket] = []
    for index, base_id in enumerate(market_order):
        market_id = f"R{round_number}_{base_id}"
        open_price = open_map[base_id] + (round_number - 1) * (50.0 if "BTC" in base_id else 5.0)
        outcome = round_outcomes[base_id]

        up_market = "_UP_" in base_id
        # outcome YES means the market statement resolves true; adjust close accordingly.
        if (up_market and outcome == "YES") or ((not up_market) and outcome == "NO"):
            close_price = round(open_price * 1.003, 6)
        else:
            close_price = round(open_price * 0.997, 6)

        open_time = start_time + timedelta(minutes=index * 5)
        close_time = open_time + timedelta(minutes=5)
        settlement_time = close_time + timedelta(minutes=1)
        direction = "up" if up_market else "down"
        asset = "BTC" if "BTC" in base_id else "ETH"

        markets.append(
            PredictionMarket(
                market_id=market_id,
                question=f"Will {asset} close {direction} in 5 minutes?",
                asset=asset,
                timeframe="5M",
                open_time=open_time,
                close_time=close_time,
                settlement_time=settlement_time,
                reference_price_open=open_price,
                reference_price_close=close_price,
                outcome=outcome,
            )
        )
    return markets


def _opposite(outcome: PredictionOutcome) -> PredictionOutcome:
    return "NO" if outcome == "YES" else "YES"


def _agent_prediction(agent_id: str, round_number: int, market_index: int, outcome: PredictionOutcome) -> tuple[str, float, float, str]:
    if agent_id == "agent_alpha":
        # Mostly accurate with deterministic one-off mistake in round 2 market 1.
        predicted = outcome
        if round_number == 2 and market_index == 1:
            predicted = _opposite(outcome)
        action = "PREDICT_YES" if predicted == "YES" else "PREDICT_NO"
        return action, 0.82, 10.0, "Trend model with confidence-weighted conviction."

    if agent_id == "agent_bravo":
        predicted = _opposite(outcome)
        action = "PREDICT_YES" if predicted == "YES" else "PREDICT_NO"
        return action, 0.75, 9.0, "Contrarian model intentionally fading market consensus."

    # agent_charlie: conservative and often abstains.
    if round_number == 1 or market_index % 2 == 0:
        return "ABSTAIN", 0.0, 0.0, "No edge signal; abstaining by risk policy."

    predicted = outcome if round_number == 2 else _opposite(outcome)
    action = "PREDICT_YES" if predicted == "YES" else "PREDICT_NO"
    return action, 0.55, 5.0, "Selective participation with moderate confidence."


def build_tournament_decisions(round_number: int, markets: list[PredictionMarket]) -> list[PredictionDecision]:
    agents = ["agent_alpha", "agent_bravo", "agent_charlie"]
    decisions: list[PredictionDecision] = []
    for index, market in enumerate(markets, start=1):
        for agent_id in agents:
            prediction, confidence, stake, reason = _agent_prediction(agent_id, round_number, index, market.outcome)
            decisions.append(
                PredictionDecision(
                    market_id=market.market_id,
                    agent_id=agent_id,
                    prediction=prediction,
                    confidence=confidence,
                    stake_units_simulated=stake,
                    reason=reason,
                )
            )
    return decisions


def _streak_bonus(base: float, streak_current: int) -> float:
    return round(base * 0.05 * min(streak_current, 3), 6)


def _score_decision(
    *,
    decision: PredictionDecision,
    settlement: PredictionSettlement,
    state: AgentState,
) -> float:
    if decision.prediction == "ABSTAIN":
        state.abstain_count += 1
        return 0.0

    state.participation_count += 1
    predicted = "YES" if decision.prediction == "PREDICT_YES" else "NO"
    base = round(decision.stake_units_simulated * max(decision.confidence, 0.10), 6)

    if predicted == settlement.outcome:
        state.correct_count += 1
        state.streak_current += 1
        state.streak_best = max(state.streak_best, state.streak_current)
        delta = round(base + _streak_bonus(base, state.streak_current - 1), 6)
    else:
        state.incorrect_count += 1
        state.streak_current = 0
        delta = round(-base, 6)

    state.cumulative_score = round(max(SCORE_FLOOR, state.cumulative_score + delta), 6)
    state.confidence_weighted_score_cumulative = round(
        max(SCORE_FLOOR, state.confidence_weighted_score_cumulative + delta),
        6,
    )
    return delta


def _accuracy(state: AgentState) -> float:
    total = state.correct_count + state.incorrect_count
    if total <= 0:
        return 0.0
    return round(state.correct_count / total, 6)


def _consistency_score(state: AgentState, total_markets: int) -> float:
    if total_markets <= 0:
        return 0.0
    participation_ratio = state.participation_count / total_markets
    return round(_accuracy(state) * participation_ratio, 6)


def _rank_leaderboard(states: dict[str, AgentState], total_markets: int, *, tournament_id: str, season_id: str) -> list[TournamentLeaderboardEntry]:
    ranked = sorted(
        states.items(),
        key=lambda kv: (
            -kv[1].cumulative_score,
            -_accuracy(kv[1]),
            -kv[1].streak_best,
            kv[0],
        ),
    )

    rows: list[TournamentLeaderboardEntry] = []
    for index, (agent_id, state) in enumerate(ranked, start=1):
        rows.append(
            TournamentLeaderboardEntry(
                tournament_id=tournament_id,
                season_id=season_id,
                rank=index,
                agent_id=agent_id,
                cumulative_score=state.cumulative_score,
                confidence_weighted_score_cumulative=state.confidence_weighted_score_cumulative,
                cumulative_accuracy=_accuracy(state),
                consistency_score=_consistency_score(state, total_markets),
                participation_count=state.participation_count,
                abstain_count=state.abstain_count,
                streak_current=state.streak_current,
                streak_best=state.streak_best,
            )
        )
    return rows


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def build_prediction_tournament_demo() -> dict:
    tournament_id = "pred_tournament_v1"
    season_id = "season_demo_2026_s1"
    round_count = 3
    base = _base_time()

    tournament = PredictionTournament(
        tournament_id=tournament_id,
        season_id=season_id,
        tournament_status="COMPLETED",
        start_time=base,
        end_time=base + timedelta(minutes=round_count * 25),
        total_rounds=round_count,
    )

    states: dict[str, AgentState] = {
        "agent_alpha": AgentState(),
        "agent_bravo": AgentState(),
        "agent_charlie": AgentState(),
    }

    rounds: list[PredictionTournamentRound] = []
    round_leaderboards: dict[str, list[TournamentLeaderboardEntry]] = {}
    round_scores: list[TournamentAgentScore] = []

    all_decisions = []
    all_settlements = []
    total_markets = 0

    for round_number in range(1, round_count + 1):
        round_start = base + timedelta(minutes=(round_number - 1) * 25)
        markets = build_tournament_markets_for_round(round_number, round_start)
        decisions = build_tournament_decisions(round_number, markets)
        settlements = [
            PredictionSettlement(
                market_id=market.market_id,
                asset=market.asset,
                timeframe=market.timeframe,
                settlement_time=market.settlement_time,
                reference_price_open=market.reference_price_open,
                reference_price_close=market.reference_price_close,
                outcome=market.outcome,
            )
            for market in markets
        ]

        round_id = f"round_{round_number:03d}"
        rounds.append(
            PredictionTournamentRound(
                tournament_id=tournament_id,
                season_id=season_id,
                round_id=round_id,
                round_number=round_number,
                round_status="SETTLED",
                start_time=round_start,
                end_time=markets[-1].settlement_time,
                markets=[m.market_id for m in markets],
            )
        )

        total_markets += len(markets)
        all_decisions.extend(decisions)
        all_settlements.extend(settlements)

        by_market = {row.market_id: row for row in settlements}
        round_delta_by_agent = {agent_id: 0.0 for agent_id in states}

        for decision in decisions:
            state = states[decision.agent_id]
            delta = _score_decision(decision=decision, settlement=by_market[decision.market_id], state=state)
            round_delta_by_agent[decision.agent_id] = round(round_delta_by_agent[decision.agent_id] + delta, 6)

        for agent_id, state in states.items():
            round_scores.append(
                TournamentAgentScore(
                    tournament_id=tournament_id,
                    season_id=season_id,
                    round_id=round_id,
                    round_number=round_number,
                    agent_id=agent_id,
                    round_score_delta=round_delta_by_agent[agent_id],
                    cumulative_score=state.cumulative_score,
                    confidence_weighted_score_cumulative=state.confidence_weighted_score_cumulative,
                    participation_count=state.participation_count,
                    abstain_count=state.abstain_count,
                    correct_count=state.correct_count,
                    incorrect_count=state.incorrect_count,
                    cumulative_accuracy=_accuracy(state),
                    streak_current=state.streak_current,
                    streak_best=state.streak_best,
                )
            )

        round_leaderboards[round_id] = _rank_leaderboard(
            states,
            total_markets,
            tournament_id=tournament_id,
            season_id=season_id,
        )

    cumulative_leaderboard = _rank_leaderboard(
        states,
        total_markets,
        tournament_id=tournament_id,
        season_id=season_id,
    )

    top_accuracy = max(states.items(), key=lambda kv: (_accuracy(kv[1]), kv[1].participation_count, kv[0]))[0]
    top_consistency = max(states.items(), key=lambda kv: (_consistency_score(kv[1], total_markets), kv[0]))[0]

    summary = TournamentSummary(
        tournament_id=tournament_id,
        season_id=season_id,
        generated_at=tournament.end_time,
        round_count=round_count,
        market_count=total_markets,
        top_accuracy_agent_id=top_accuracy,
        top_consistency_agent_id=top_consistency,
        top_score_agent_id=cumulative_leaderboard[0].agent_id,
        participation_stats={
            "agent_count": len(states),
            "total_market_events": total_markets,
            "total_decisions": len(all_decisions),
            "total_participating_predictions": sum(s.participation_count for s in states.values()),
            "total_abstains": sum(s.abstain_count for s in states.values()),
        },
    )

    generated_at = tournament.end_time.isoformat().replace("+00:00", "Z")
    tournament_payload = {
        "schema_version": "agent_arena.prediction_tournament_demo.v1",
        "generated_at": generated_at,
        "tournament": tournament.model_dump(mode="json"),
        "safety": {
            "local_deterministic_simulation_only": True,
            "no_network_calls": True,
            "no_blockchain_writes": True,
            "no_live_trading": True,
            "no_external_apis": True,
            "no_copy_trading": True,
            "no_token_or_staking_logic": True,
        },
    }
    rounds_payload = {
        "schema_version": "agent_arena.prediction_tournament_rounds_demo.v1",
        "generated_at": generated_at,
        "rounds": [row.model_dump(mode="json") for row in rounds],
        "round_leaderboards": {
            round_id: [entry.model_dump(mode="json") for entry in entries]
            for round_id, entries in round_leaderboards.items()
        },
    }
    scores_payload = {
        "schema_version": "agent_arena.prediction_tournament_scores_demo.v1",
        "generated_at": generated_at,
        "scores": [row.model_dump(mode="json") for row in round_scores],
    }
    leaderboard_payload = {
        "schema_version": "agent_arena.prediction_tournament_leaderboard_demo.v1",
        "generated_at": generated_at,
        "cumulative_leaderboard": [row.model_dump(mode="json") for row in cumulative_leaderboard],
    }
    summary_payload = {
        "schema_version": "agent_arena.prediction_tournament_summary_demo.v1",
        "generated_at": generated_at,
        "summary": summary.model_dump(mode="json"),
        "top_accuracy": summary.top_accuracy_agent_id,
        "top_consistency": summary.top_consistency_agent_id,
        "participation_stats": summary.participation_stats,
    }

    _write_json(TOURNAMENT_PATH, tournament_payload)
    _write_json(ROUNDS_PATH, rounds_payload)
    _write_json(SCORES_PATH, scores_payload)
    _write_json(LEADERBOARD_PATH, leaderboard_payload)
    _write_json(SUMMARY_PATH, summary_payload)

    return {
        "schema_version": "agent_arena.prediction_tournament_demo_run.v1",
        "generated_at": generated_at,
        "tournament_path": str(TOURNAMENT_PATH),
        "rounds_path": str(ROUNDS_PATH),
        "scores_path": str(SCORES_PATH),
        "leaderboard_path": str(LEADERBOARD_PATH),
        "summary_path": str(SUMMARY_PATH),
        "tournament": tournament_payload,
        "rounds": rounds_payload,
        "scores": scores_payload,
        "leaderboard": leaderboard_payload,
        "summary": summary_payload,
    }
