from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.contracts.prediction_market_v1 import (
    PredictionDecision,
    PredictionLeaderboardEntry,
    PredictionMarket,
    PredictionOutcome,
    PredictionScore,
    PredictionSettlement,
)


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market"
MARKETS_PATH = ARTIFACT_DIR / "prediction_markets_demo.json"
DECISIONS_PATH = ARTIFACT_DIR / "prediction_decisions_demo.json"
SETTLEMENTS_PATH = ARTIFACT_DIR / "prediction_settlements_demo.json"
LEADERBOARD_PATH = ARTIFACT_DIR / "prediction_leaderboard_demo.json"


def _base_time() -> datetime:
    return datetime(2026, 5, 10, 12, 0, 0, tzinfo=UTC)


def build_prediction_markets() -> list[PredictionMarket]:
    base = _base_time()
    market_defs = [
        ("BTC_UP_5M", "BTC", 100_000.0, 100_300.0),
        ("BTC_DOWN_5M", "BTC", 100_300.0, 99_900.0),
        ("ETH_UP_5M", "ETH", 5_000.0, 5_040.0),
        ("ETH_DOWN_5M", "ETH", 5_040.0, 4_980.0),
    ]

    markets: list[PredictionMarket] = []
    for index, (market_id, asset, open_price, close_price) in enumerate(market_defs):
        open_time = base + timedelta(minutes=index * 5)
        close_time = open_time + timedelta(minutes=5)
        settlement_time = close_time + timedelta(minutes=1)
        outcome: PredictionOutcome = "YES" if close_price > open_price else "NO"
        direction = "up" if market_id.endswith("UP_5M") else "down"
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


def build_prediction_decisions(markets: list[PredictionMarket]) -> list[PredictionDecision]:
    templates: dict[str, tuple[str, float, float, str]] = {
        "agent_alpha": ("PREDICT_YES", 0.80, 10.0, "Momentum bias: expects continuation move."),
        "agent_bravo": ("PREDICT_NO", 0.70, 8.0, "Mean reversion bias: expects reversal."),
        "agent_charlie": ("ABSTAIN", 0.00, 0.0, "No edge under current uncertainty."),
    }

    decisions: list[PredictionDecision] = []
    for market in markets:
        expected_yes = market.market_id.endswith("UP_5M")
        for agent_id, (base_prediction, confidence, stake, base_reason) in templates.items():
            prediction = base_prediction
            if agent_id == "agent_bravo":
                prediction = "PREDICT_NO" if expected_yes else "PREDICT_YES"
            elif agent_id == "agent_alpha":
                prediction = "PREDICT_YES" if expected_yes else "PREDICT_NO"

            decisions.append(
                PredictionDecision(
                    market_id=market.market_id,
                    agent_id=agent_id,
                    prediction=prediction,
                    confidence=confidence,
                    stake_units_simulated=stake,
                    reason=base_reason,
                )
            )
    return decisions


def build_prediction_settlements(markets: list[PredictionMarket]) -> list[PredictionSettlement]:
    return [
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


def _score_decision(decision: PredictionDecision, settlement: PredictionSettlement) -> PredictionScore:
    if decision.prediction == "ABSTAIN":
        return PredictionScore(
            market_id=decision.market_id,
            agent_id=decision.agent_id,
            prediction=decision.prediction,
            confidence=decision.confidence,
            stake_units_simulated=decision.stake_units_simulated,
            outcome=settlement.outcome,
            score_delta=0.0,
            reason="ABSTAIN: no stake risked and no score change.",
        )

    predicted_outcome: PredictionOutcome = "YES" if decision.prediction == "PREDICT_YES" else "NO"
    if predicted_outcome == settlement.outcome:
        delta = round(decision.stake_units_simulated * max(decision.confidence, 0.10), 6)
        reason = "Correct binary prediction: positive score delta."
    else:
        delta = round(-decision.stake_units_simulated * max(decision.confidence, 0.10), 6)
        reason = "Incorrect binary prediction: negative score delta."

    return PredictionScore(
        market_id=decision.market_id,
        agent_id=decision.agent_id,
        prediction=decision.prediction,
        confidence=decision.confidence,
        stake_units_simulated=decision.stake_units_simulated,
        outcome=settlement.outcome,
        score_delta=delta,
        reason=reason,
    )


def score_prediction_decisions(
    decisions: list[PredictionDecision],
    settlements: list[PredictionSettlement],
) -> list[PredictionScore]:
    settlements_by_market = {row.market_id: row for row in settlements}
    return [_score_decision(decision, settlements_by_market[decision.market_id]) for decision in decisions]


def build_prediction_leaderboard(scores: list[PredictionScore]) -> list[PredictionLeaderboardEntry]:
    by_agent: dict[str, dict[str, float | int]] = {}
    for score in scores:
        row = by_agent.setdefault(
            score.agent_id,
            {
                "total_score": 0.0,
                "total_stake_units_simulated": 0.0,
                "correct_predictions": 0,
                "incorrect_predictions": 0,
                "abstained_predictions": 0,
            },
        )
        row["total_score"] = round(float(row["total_score"]) + score.score_delta, 6)
        row["total_stake_units_simulated"] = round(
            float(row["total_stake_units_simulated"]) + score.stake_units_simulated,
            6,
        )
        if score.prediction == "ABSTAIN":
            row["abstained_predictions"] = int(row["abstained_predictions"]) + 1
        elif score.score_delta > 0:
            row["correct_predictions"] = int(row["correct_predictions"]) + 1
        elif score.score_delta < 0:
            row["incorrect_predictions"] = int(row["incorrect_predictions"]) + 1

    ranked = sorted(
        by_agent.items(),
        key=lambda kv: (-float(kv[1]["total_score"]), -int(kv[1]["correct_predictions"]), kv[0]),
    )
    return [
        PredictionLeaderboardEntry(
            rank=index,
            agent_id=agent_id,
            total_score=float(summary["total_score"]),
            total_stake_units_simulated=float(summary["total_stake_units_simulated"]),
            correct_predictions=int(summary["correct_predictions"]),
            incorrect_predictions=int(summary["incorrect_predictions"]),
            abstained_predictions=int(summary["abstained_predictions"]),
        )
        for index, (agent_id, summary) in enumerate(ranked, start=1)
    ]


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def build_prediction_market_demo() -> dict:
    markets = build_prediction_markets()
    decisions = build_prediction_decisions(markets)
    settlements = build_prediction_settlements(markets)
    scores = score_prediction_decisions(decisions, settlements)
    leaderboard = build_prediction_leaderboard(scores)

    generated_at = _base_time().isoformat().replace("+00:00", "Z")
    markets_payload = {
        "schema_version": "agent_arena.prediction_markets_demo.v1",
        "generated_at": generated_at,
        "markets": [row.model_dump(mode="json") for row in markets],
    }
    decisions_payload = {
        "schema_version": "agent_arena.prediction_decisions_demo.v1",
        "generated_at": generated_at,
        "decisions": [row.model_dump(mode="json") for row in decisions],
    }
    settlements_payload = {
        "schema_version": "agent_arena.prediction_settlements_demo.v1",
        "generated_at": generated_at,
        "settlements": [row.model_dump(mode="json") for row in settlements],
        "scores": [row.model_dump(mode="json") for row in scores],
    }
    leaderboard_payload = {
        "schema_version": "agent_arena.prediction_leaderboard_demo.v1",
        "generated_at": generated_at,
        "leaderboard": [row.model_dump(mode="json") for row in leaderboard],
        "safety": {
            "local_deterministic_simulation_only": True,
            "no_network_calls": True,
            "no_blockchain_writes": True,
            "no_live_trading": True,
            "no_real_money": True,
            "no_external_market_integration": True,
        },
    }

    _write_json(MARKETS_PATH, markets_payload)
    _write_json(DECISIONS_PATH, decisions_payload)
    _write_json(SETTLEMENTS_PATH, settlements_payload)
    _write_json(LEADERBOARD_PATH, leaderboard_payload)

    return {
        "schema_version": "agent_arena.prediction_market_demo_run.v1",
        "generated_at": generated_at,
        "markets_path": str(MARKETS_PATH),
        "decisions_path": str(DECISIONS_PATH),
        "settlements_path": str(SETTLEMENTS_PATH),
        "leaderboard_path": str(LEADERBOARD_PATH),
        "markets": markets_payload,
        "decisions": decisions_payload,
        "settlements": settlements_payload,
        "leaderboard": leaderboard_payload,
    }
