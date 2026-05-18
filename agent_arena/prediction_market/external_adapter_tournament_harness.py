from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from agent_arena.contracts.external_prediction_agent_adapter_v1 import (
    ExternalPredictionAgentContext,
    ExternalPredictionAgentResult,
)
from agent_arena.contracts.prediction_market_v1 import PredictionDecision, PredictionSettlement
from agent_arena.contracts.prediction_tournament_v1 import TournamentAgentScore, TournamentLeaderboardEntry
from agent_arena.prediction_market import tournament_engine as tournament
from agent_arena.prediction_market.external_agent_sdk import (
    ExternalPredictionAgentAdapter,
    _block_network_calls,
    _enforce_write_scope,
    build_external_prediction_agent_registry,
    validate_external_prediction_adapter,
)


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market" / "external_agents" / "tournament_harness"

RESULTS_PATH = ARTIFACT_DIR / "external_adapter_tournament_results.json"
SCORES_PATH = ARTIFACT_DIR / "external_adapter_tournament_scores.json"
LEADERBOARD_PATH = ARTIFACT_DIR / "external_adapter_tournament_leaderboard.json"
VALIDATION_PATH = ARTIFACT_DIR / "external_adapter_tournament_validation.json"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _context_for_market(
    *,
    round_row: dict[str, Any],
    market_id: str,
    market_question: str,
    market_index: int,
) -> ExternalPredictionAgentContext:
    round_start = datetime.fromisoformat(str(round_row["start_time"]).replace("Z", "+00:00"))
    return ExternalPredictionAgentContext(
        context_id=f"{round_row['round_id']}:{market_id}",
        tournament_id=str(round_row["tournament_id"]),
        season_id=str(round_row["season_id"]),
        round_id=str(round_row["round_id"]),
        round_number=int(round_row["round_number"]),
        market_id=market_id,
        market_question=market_question,
        deterministic_decision_time=round_start + timedelta(minutes=market_index),
    )


def _convert_external_result_to_prediction_decision(
    *,
    result: ExternalPredictionAgentResult,
    market_id: str,
    default_stake_units: float = 10.0,
) -> PredictionDecision:
    prediction = str(result.decision.prediction)
    confidence = float(result.decision.confidence)

    if prediction not in {"PREDICT_YES", "PREDICT_NO", "ABSTAIN"}:
        raise ValueError(f"Unsupported prediction '{prediction}' from adapter_id={result.adapter_id}")
    if confidence < 0 or confidence > 1:
        raise ValueError(f"Confidence out of bounds from adapter_id={result.adapter_id}: {confidence}")

    stake_units = 0.0 if prediction == "ABSTAIN" else round(default_stake_units, 6)
    reasoning = (result.decision.reasoning_summary or "Deterministic adapter decision.").strip()
    if len(reasoning) < 3:
        reasoning = "Deterministic adapter decision."

    return PredictionDecision(
        market_id=market_id,
        agent_id=str(result.agent_id),
        prediction=prediction,
        confidence=confidence,
        stake_units_simulated=stake_units,
        reason=reasoning,
    )


def _build_round_market_maps(rounds: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    round_maps: dict[str, dict[str, Any]] = {}
    for round_row in rounds:
        round_number = int(round_row["round_number"])
        round_start = datetime.fromisoformat(str(round_row["start_time"]).replace("Z", "+00:00"))
        markets = tournament.build_tournament_markets_for_round(round_number, round_start)
        round_maps[str(round_row["round_id"])] = {
            "markets": markets,
            "market_map": {market.market_id: market for market in markets},
        }
    return round_maps


def _build_contexts(rounds: list[dict[str, Any]], round_market_maps: dict[str, dict[str, Any]]) -> list[ExternalPredictionAgentContext]:
    contexts: list[ExternalPredictionAgentContext] = []
    for round_row in sorted(rounds, key=lambda row: int(row["round_number"])):
        round_id = str(round_row["round_id"])
        market_map = round_market_maps[round_id]["market_map"]
        for market_index, market_id in enumerate(round_row["markets"], start=1):
            market = market_map[market_id]
            contexts.append(
                _context_for_market(
                    round_row=round_row,
                    market_id=market_id,
                    market_question=market.question,
                    market_index=market_index,
                )
            )
    return contexts


def run_external_adapter_tournament_harness(
    *,
    adapters: list[ExternalPredictionAgentAdapter] | None = None,
) -> dict[str, Any]:
    tournament_payload = tournament.build_prediction_tournament_demo()
    rounds = list(tournament_payload["rounds"]["rounds"])
    round_market_maps = _build_round_market_maps(rounds)
    contexts = _build_contexts(rounds, round_market_maps)

    adapter_objects = list(adapters or build_external_prediction_agent_registry())
    adapter_objects = sorted(adapter_objects, key=lambda adapter: adapter.get_agent_metadata().adapter_id)

    validation_results: list[dict[str, Any]] = []
    external_results: list[dict[str, Any]] = []

    decision_map: dict[tuple[str, str], PredictionDecision] = {}
    # key: (agent_id, context_id)

    for adapter in adapter_objects:
        validation = validate_external_prediction_adapter(adapter, contexts)
        validation_results.append(validation)

        meta = adapter.get_agent_metadata()
        for context in contexts:
            with _block_network_calls(), _enforce_write_scope(ROOT / "artifacts"):
                raw_result = adapter.predict(context)
            result = ExternalPredictionAgentResult.model_validate(
                raw_result.model_dump(mode="json") if isinstance(raw_result, ExternalPredictionAgentResult) else raw_result
            )
            decision = _convert_external_result_to_prediction_decision(result=result, market_id=context.market_id)
            PredictionDecision.model_validate(decision.model_dump(mode="json"))

            decision_map[(meta.agent_id, context.context_id)] = decision
            external_results.append(result.model_dump(mode="json"))

    states = {adapter.get_agent_metadata().agent_id: tournament.AgentState() for adapter in adapter_objects}
    round_scores: list[TournamentAgentScore] = []
    round_leaderboards: dict[str, list[TournamentLeaderboardEntry]] = {}
    total_markets = 0

    for round_row in sorted(rounds, key=lambda row: int(row["round_number"])):
        round_id = str(round_row["round_id"])
        round_number = int(round_row["round_number"])
        markets = round_market_maps[round_id]["markets"]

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
        by_market = {row.market_id: row for row in settlements}
        round_delta_by_agent = {agent_id: 0.0 for agent_id in states}

        for market_index, market_id in enumerate(round_row["markets"], start=1):
            context_id = f"{round_id}:{market_id}"
            _ = market_index
            for agent_id in sorted(states):
                decision = decision_map[(agent_id, context_id)]
                state = states[agent_id]
                delta = tournament._score_decision(decision=decision, settlement=by_market[market_id], state=state)
                round_delta_by_agent[agent_id] = round(round_delta_by_agent[agent_id] + delta, 6)

        total_markets += len(markets)

        for agent_id in sorted(states):
            state = states[agent_id]
            round_scores.append(
                TournamentAgentScore(
                    tournament_id=str(round_row["tournament_id"]),
                    season_id=str(round_row["season_id"]),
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
                    cumulative_accuracy=tournament._accuracy(state),
                    streak_current=state.streak_current,
                    streak_best=state.streak_best,
                )
            )

        round_leaderboards[round_id] = tournament._rank_leaderboard(
            states,
            total_markets,
            tournament_id=str(round_row["tournament_id"]),
            season_id=str(round_row["season_id"]),
        )

    last_round = max(rounds, key=lambda row: int(row["round_number"]))
    cumulative_leaderboard = tournament._rank_leaderboard(
        states,
        total_markets,
        tournament_id=str(last_round["tournament_id"]),
        season_id=str(last_round["season_id"]),
    )

    results_payload = {
        "schema_version": "agent_arena.external_adapter_tournament_results.v1",
        "module": "prediction_market",
        "tournament_id": str(last_round["tournament_id"]),
        "season_id": str(last_round["season_id"]),
        "adapter_count": len(adapter_objects),
        "context_count": len(contexts),
        "external_results": sorted(external_results, key=lambda row: (row["adapter_id"], row["context_id"])),
        "safety": {
            "local_deterministic_simulation_only": True,
            "no_network_calls": True,
            "no_keeta_changes": True,
            "no_live_trading": True,
            "no_external_apis": True,
        },
    }

    scores_payload = {
        "schema_version": "agent_arena.external_adapter_tournament_scores.v1",
        "module": "prediction_market",
        "tournament_id": str(last_round["tournament_id"]),
        "season_id": str(last_round["season_id"]),
        "scores": [row.model_dump(mode="json") for row in round_scores],
    }

    leaderboard_payload = {
        "schema_version": "agent_arena.external_adapter_tournament_leaderboard.v1",
        "module": "prediction_market",
        "tournament_id": str(last_round["tournament_id"]),
        "season_id": str(last_round["season_id"]),
        "round_leaderboards": {
            round_id: [entry.model_dump(mode="json") for entry in entries]
            for round_id, entries in sorted(round_leaderboards.items())
        },
        "cumulative_leaderboard": [row.model_dump(mode="json") for row in cumulative_leaderboard],
    }

    validation_payload = {
        "schema_version": "agent_arena.external_adapter_tournament_validation.v1",
        "module": "prediction_market",
        "validated_adapter_count": len(validation_results),
        "validation_results": sorted(validation_results, key=lambda row: row["adapter_id"]),
        "converted_prediction_decisions_count": len(decision_map),
        "deterministic": True,
    }

    _write_json(RESULTS_PATH, results_payload)
    _write_json(SCORES_PATH, scores_payload)
    _write_json(LEADERBOARD_PATH, leaderboard_payload)
    _write_json(VALIDATION_PATH, validation_payload)

    return {
        "schema_version": "agent_arena.external_adapter_tournament_harness_run.v1",
        "results": results_payload,
        "scores": scores_payload,
        "leaderboard": leaderboard_payload,
        "validation": validation_payload,
        "paths": {
            "results_path": str(RESULTS_PATH),
            "scores_path": str(SCORES_PATH),
            "leaderboard_path": str(LEADERBOARD_PATH),
            "validation_path": str(VALIDATION_PATH),
        },
    }
