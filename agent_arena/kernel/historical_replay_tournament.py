from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.agent_decision_context import build_agent_decision_context
from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.storage.jsonl_store import read_jsonl


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _sha256_json(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def _volatility_state(atr_pct_14: float) -> str:
    if atr_pct_14 >= 0.03:
        return "high"
    if atr_pct_14 >= 0.015:
        return "elevated"
    if atr_pct_14 <= 0.005:
        return "calm"
    return "normal"


def _risk_state(volatility_state: str) -> str:
    if volatility_state == "high":
        return "elevated"
    if volatility_state == "elevated":
        return "moderate"
    return "calm"


def _trend_from_direction(value: str | None) -> str:
    direction = str(value or "").lower()
    if direction == "up":
        return "bullish"
    if direction == "down":
        return "bearish"
    return "range_bound"


def _build_timeframe_intelligence(ctx: MarketContextV1) -> dict[str, dict[str, object]]:
    t15 = _trend_from_direction(ctx.htf_15_trend_direction)
    t60 = _trend_from_direction(ctx.htf_60_trend_direction)
    t240 = _trend_from_direction(ctx.htf_240_trend_direction)
    atr_14 = _to_float(ctx.atr_pct_14, 0.01)
    atr_72 = _to_float(ctx.atr_pct_72, atr_14)
    return {
        "15m": {
            "trend": t15,
            "momentum": "strong" if t15 in {"bullish", "bearish"} else "unavailable",
            "rsi_14": None,
            "macd_state": "unavailable",
            "atr_state": _volatility_state(atr_14) if ctx.atr_pct_14 is not None else "unavailable",
            "regime": "momentum_expansion" if t15 in {"bullish", "bearish"} else "compression",
        },
        "1h": {
            "trend": t60,
            "momentum": "strong" if t60 in {"bullish", "bearish"} else "unavailable",
            "rsi_14": None,
            "macd_state": "unavailable",
            "atr_state": _volatility_state(atr_14) if ctx.atr_pct_14 is not None else "unavailable",
            "regime": "bullish_trend" if t60 == "bullish" else "bearish_trend" if t60 == "bearish" else "range_bound",
        },
        "4h": {
            "trend": t240,
            "momentum": "strong" if t240 in {"bullish", "bearish"} else "unavailable",
            "rsi_14": None,
            "macd_state": "unavailable",
            "atr_state": _volatility_state(atr_72) if ctx.atr_pct_72 is not None or ctx.atr_pct_14 is not None else "unavailable",
            "regime": "bullish_trend" if t240 == "bullish" else "bearish_trend" if t240 == "bearish" else "compression",
        },
    }


def _build_alignment(ctx: MarketContextV1, timeframe_intelligence: dict[str, dict[str, object]]) -> dict[str, object]:
    score_raw = _to_float(ctx.higher_timeframe_alignment_score, 0.0)
    score = round(max(0.0, min(1.0, (score_raw + 1.0) / 2.0)), 2)
    t15 = str(timeframe_intelligence["15m"]["trend"])
    t240 = str(timeframe_intelligence["4h"]["trend"])
    if score >= 0.67 and t240 == "bullish" and t15 == "bullish":
        state = "bullish_alignment"
    elif score <= 0.33 and t240 == "bearish" and t15 == "bearish":
        state = "bearish_alignment"
    elif str(ctx.canonical_compression_label or "").lower() in {"yes", "true", "compression"}:
        state = "compression_building"
    elif abs(score_raw) <= 0.15:
        state = "reversal_risk"
    else:
        state = "mixed_conditions"

    conflict_state = "low" if score >= 0.65 else "high" if score <= 0.35 else "moderate"
    htf_bias = "bullish" if t240 == "bullish" else "bearish" if t240 == "bearish" else "neutral"
    ltf_momentum = "accelerating" if t15 == "bullish" else "decelerating" if t15 == "bearish" else "stable"
    summary = (
        "Higher and lower timeframes are aligned bullish with moderate momentum confirmation."
        if state == "bullish_alignment"
        else "Higher and lower timeframes are aligned bearish with moderate momentum confirmation."
        if state == "bearish_alignment"
        else "Multi-timeframe compression is building with low directional commitment."
        if state == "compression_building"
        else "Timeframes are mixed with elevated directional disagreement."
        if state == "reversal_risk"
        else "Timeframe signals are mixed with partial alignment."
    )
    return {
        "alignment_score": score,
        "alignment_state": state,
        "higher_timeframe_bias": htf_bias,
        "lower_timeframe_momentum": ltf_momentum,
        "conflict_state": conflict_state,
        "summary": summary,
    }


def _build_market_context_packet(ctx: MarketContextV1) -> dict[str, object]:
    timeframe_intelligence = _build_timeframe_intelligence(ctx)
    alignment = _build_alignment(ctx, timeframe_intelligence)
    atr_pct_14 = _to_float(ctx.atr_pct_14, 0.01)
    vol_state = _volatility_state(atr_pct_14) if ctx.atr_pct_14 is not None else "unavailable"
    risk = _risk_state(vol_state) if vol_state != "unavailable" else "unknown"
    market_regime = str(ctx.canonical_primary_regime or "range_bound").lower()
    directional_summary = (
        f"Higher timeframe bias is {alignment['higher_timeframe_bias']} while lower timeframe momentum is "
        f"{alignment['lower_timeframe_momentum']}; conflict is {alignment['conflict_state']}."
    )
    return {
        "context_id": ctx.context_id,
        "timestamp": ctx.base_ts.isoformat().replace("+00:00", "Z"),
        "symbol": ctx.symbol,
        "timeframe": ctx.timeframe,
        "price": _to_float(ctx.base_close),
        "technical_indicators": {
            "atr_pct_14": ctx.atr_pct_14,
            "atr_pct_72": ctx.atr_pct_72,
            "distance_from_ma_72_pct": ctx.distance_from_ma_72_pct,
            "ma_slope_72": ctx.ma_slope_72,
            "rsi14": None,
            "macd_line": None,
            "macd_signal": None,
            "macd_histogram": None,
            "ema20": None,
            "ema50": None,
        },
        "timeframe_intelligence": timeframe_intelligence,
        "cross_timeframe_alignment": alignment,
        "market_regime": market_regime,
        "volatility_state": vol_state,
        "risk_state": risk,
        "directional_summary": directional_summary,
        "agent_context": {
            "market": f"{ctx.symbol}/USD",
            "timeframe": ctx.timeframe,
            "market_regime": market_regime,
            "higher_timeframe_bias": alignment["higher_timeframe_bias"],
            "lower_timeframe_momentum": alignment["lower_timeframe_momentum"],
            "timeframe_alignment": alignment["alignment_state"],
            "conflict_state": alignment["conflict_state"],
            "alignment_score": alignment["alignment_score"],
            "allowed_actions": ["BUY_YES", "BUY_NO", "HOLD"],
        },
    }


def build_historical_replay_dataset(
    *,
    source_contexts_path: Path,
    output_dataset_path: Path,
    symbol: str = "BTC",
    timeframe: str = "15m",
    max_rounds: int = 180,
) -> dict[str, object]:
    rows = [MarketContextV1.model_validate(row) for row in read_jsonl(source_contexts_path)]
    symbol_norm = symbol.upper().strip()
    selected = [row for row in rows if row.symbol.upper().startswith(symbol_norm)]
    if len(selected) < 2:
        raise ValueError("Need at least two context rows for replay dataset generation.")

    usable = selected[: max(2, int(max_rounds) + 1)]
    rounds: list[dict[str, object]] = []
    for idx in range(len(usable) - 1):
        current = usable[idx]
        nxt = usable[idx + 1]
        current_close = _to_float(current.base_close, 0.0)
        next_close = _to_float(nxt.base_close, current_close)
        delta = next_close - current_close
        direction = "UP" if delta > 0 else "DOWN" if delta < 0 else "FLAT"
        magnitude = round(abs(delta) / max(abs(current_close), 1e-9), 6)
        rounds.append(
            {
                "round_id": f"replay_{idx + 1:04d}",
                "timestamp": current.base_ts.isoformat().replace("+00:00", "Z"),
                "market_context": _build_market_context_packet(current),
                "agent_decision_context": build_agent_decision_context(
                    current,
                    round_id=f"replay_{idx + 1:04d}",
                    replay_window_id="btc_replay_dataset_v1",
                    allowed_actions=["BUY_YES", "BUY_NO", "HOLD"],
                    operator_metadata={
                        "runtime_surface": "historical_replay_dataset",
                        "outcome_excluded_from_context": True,
                    },
                ).model_dump(mode="json"),
                "future_outcome": {
                    "direction": direction,
                    "magnitude": magnitude,
                },
            }
        )

    dataset = {
        "schema_version": "agent_arena.historical_replay_dataset.v1",
        "dataset_id": "btc_replay_dataset_v1",
        "symbol": symbol_norm,
        "timeframe": timeframe,
        "generated_at": _utc_now(),
        "source_context_path": str(source_contexts_path),
        "rounds": rounds,
    }
    output_dataset_path.parent.mkdir(parents=True, exist_ok=True)
    output_dataset_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return dataset


@dataclass(frozen=True)
class ReplayAgentPolicy:
    agent_id: str
    style: str

    def decide(self, market_context: dict[str, object]) -> dict[str, object]:
        alignment = market_context.get("cross_timeframe_alignment") or {}
        regime = str(market_context.get("market_regime") or "range_bound")
        htf_bias = str(alignment.get("higher_timeframe_bias") or "neutral")
        ltf = str(alignment.get("lower_timeframe_momentum") or "stable")
        conflict = str(alignment.get("conflict_state") or "moderate")
        score = float(alignment.get("alignment_score") or 0.5)

        if self.style == "trend":
            if htf_bias == "bullish" and ltf in {"accelerating", "stable"} and conflict != "high":
                return {"action": "BUY_YES", "confidence": round(min(0.95, 0.55 + score * 0.4), 2)}
            if htf_bias == "bearish" and ltf in {"decelerating", "stable"} and conflict != "high":
                return {"action": "BUY_NO", "confidence": round(min(0.95, 0.55 + (1 - score) * 0.4), 2)}
            return {"action": "HOLD", "confidence": 0.45}

        if self.style == "reversal":
            if conflict == "high":
                return {"action": "BUY_NO" if htf_bias == "bullish" else "BUY_YES" if htf_bias == "bearish" else "HOLD", "confidence": 0.58}
            if regime in {"volatile_reversal", "range", "range_bound"}:
                return {"action": "BUY_NO" if ltf == "accelerating" else "BUY_YES" if ltf == "decelerating" else "HOLD", "confidence": 0.54}
            return {"action": "HOLD", "confidence": 0.42}

        if self.style == "volatility":
            vol_state = str(market_context.get("volatility_state") or "normal")
            if vol_state in {"high", "elevated"} and conflict == "high":
                return {"action": "HOLD", "confidence": 0.6}
            if htf_bias == "bullish" and conflict == "low":
                return {"action": "BUY_YES", "confidence": 0.57}
            if htf_bias == "bearish" and conflict == "low":
                return {"action": "BUY_NO", "confidence": 0.57}
            return {"action": "HOLD", "confidence": 0.5}

        return {"action": "HOLD", "confidence": 0.5}


def _score_decision(action: str, direction: str, magnitude: float) -> tuple[float, bool]:
    bounded = max(0.0, min(1.0, float(magnitude) * 100.0))
    win = False
    if action == "HOLD":
        return (0.08 if bounded < 0.35 else -0.02, False)
    if direction == "FLAT":
        return (0.02 if action == "HOLD" else -0.03, False)
    if action == "BUY_YES" and direction == "UP":
        win = True
        return (0.12 + (bounded * 0.88), win)
    if action == "BUY_NO" and direction == "DOWN":
        win = True
        return (0.12 + (bounded * 0.88), win)
    return (-0.12 - (bounded * 0.88), win)


def run_historical_replay_tournament(
    *,
    dataset_path: Path,
    leaderboard_path: Path,
    performance_history_path: Path,
    run_result_path: Path,
    manifest_path: Path,
) -> dict[str, object]:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    rounds = list(dataset.get("rounds") or [])
    policies = [
        ReplayAgentPolicy(agent_id="atlas_trend_agent", style="trend"),
        ReplayAgentPolicy(agent_id="nova_reversal_agent", style="reversal"),
        ReplayAgentPolicy(agent_id="pulse_volatility_agent", style="volatility"),
    ]
    allowed_actions = {"BUY_YES", "BUY_NO", "HOLD"}
    decisions: list[dict[str, object]] = []
    per_agent_scores: dict[str, list[float]] = defaultdict(list)
    per_agent_regime: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    wins: dict[str, int] = defaultdict(int)
    losses: dict[str, int] = defaultdict(int)

    for replay_round in rounds:
        outcome = replay_round.get("future_outcome") or {}
        direction = str(outcome.get("direction") or "FLAT")
        magnitude = float(outcome.get("magnitude") or 0.0)
        context = replay_round.get("market_context") or {}
        decision_context = replay_round.get("agent_decision_context") or {}
        regime = str(context.get("market_regime") or "range_bound")
        for policy in policies:
            decision = policy.decide(context)
            action = str(decision.get("action") or "HOLD")
            if action not in allowed_actions:
                action = "HOLD"
            score, is_win = _score_decision(action, direction, magnitude)
            if is_win:
                wins[policy.agent_id] += 1
            elif action != "HOLD":
                losses[policy.agent_id] += 1
            per_agent_scores[policy.agent_id].append(score)
            per_agent_regime[policy.agent_id][regime].append(score)
            decisions.append(
                {
                    "round_id": replay_round["round_id"],
                    "timestamp": replay_round["timestamp"],
                    "agent_id": policy.agent_id,
                    "style": policy.style,
                    "action": action,
                    "confidence": float(decision.get("confidence") or 0.5),
                    "future_direction": direction,
                    "future_magnitude": magnitude,
                    "score": round(score, 6),
                    "market_regime": regime,
                    "agent_decision_context": decision_context,
                }
            )

    performance_history: list[dict[str, object]] = []
    leaderboard: list[dict[str, object]] = []
    for rank_agent in sorted(per_agent_scores.keys()):
        scores = per_agent_scores[rank_agent]
        rounds_played = len(scores)
        cumulative_score = round(sum(scores), 6)
        mean_score = cumulative_score / max(1, rounds_played)
        variance = sum((row - mean_score) ** 2 for row in scores) / max(1, rounds_played)
        consistency = round(1.0 / (1.0 + variance), 6)
        regime_map = per_agent_regime[rank_agent]
        regime_avg = {key: (sum(vals) / max(1, len(vals))) for key, vals in regime_map.items()}
        best_regime = max(regime_avg.items(), key=lambda kv: kv[1])[0] if regime_avg else "unknown"
        worst_regime = min(regime_avg.items(), key=lambda kv: kv[1])[0] if regime_avg else "unknown"
        total_directional = wins[rank_agent] + losses[rank_agent]
        win_rate = round((wins[rank_agent] / total_directional), 6) if total_directional > 0 else 0.0
        history_row = {
            "agent_id": rank_agent,
            "rounds_played": rounds_played,
            "wins": wins[rank_agent],
            "losses": losses[rank_agent],
            "win_rate": win_rate,
            "cumulative_score": cumulative_score,
            "best_regime": best_regime,
            "worst_regime": worst_regime,
            "consistency_score": consistency,
        }
        performance_history.append(history_row)
        leaderboard.append(
            {
                "agent_id": rank_agent,
                "cumulative_score": cumulative_score,
                "win_rate": win_rate,
                "consistency_score": consistency,
                "regime_specialization": best_regime,
            }
        )

    leaderboard.sort(
        key=lambda row: (-float(row["cumulative_score"]), -float(row["consistency_score"]), -float(row["win_rate"]), row["agent_id"])
    )
    for idx, row in enumerate(leaderboard, start=1):
        row["rank"] = idx

    run_result = {
        "schema_version": "agent_arena.historical_replay_tournament_run.v1",
        "run_id": f"historical_replay_{dataset.get('dataset_id')}",
        "dataset_id": dataset.get("dataset_id"),
        "generated_at": _utc_now(),
        "rounds_replayed": len(rounds),
        "agents_evaluated": len(leaderboard),
        "scoring_logic_version": "replay_directional_v1",
        "allowed_actions": ["BUY_YES", "BUY_NO", "HOLD"],
        "decision_context_schema_version": "agent_arena.agent_decision_context.v1",
        "decisions": decisions,
    }

    leaderboard_payload = {
        "schema_version": "agent_arena.historical_replay_leaderboard.v1",
        "dataset_id": dataset.get("dataset_id"),
        "rounds_replayed": len(rounds),
        "rows": leaderboard,
    }
    history_payload = {
        "schema_version": "agent_arena.historical_replay_performance_history.v1",
        "dataset_id": dataset.get("dataset_id"),
        "rows": performance_history,
    }

    run_result_path.parent.mkdir(parents=True, exist_ok=True)
    leaderboard_path.parent.mkdir(parents=True, exist_ok=True)
    performance_history_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    run_result_path.write_text(json.dumps(run_result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    leaderboard_path.write_text(json.dumps(leaderboard_payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    performance_history_path.write_text(json.dumps(history_payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    manifest = {
        "schema_version": "agent_arena.historical_replay_manifest.v1",
        "generated_at": _utc_now(),
        "dataset_id": dataset.get("dataset_id"),
        "dataset_hash": _sha256_json(dataset),
        "run_hash": _sha256_json(run_result),
        "leaderboard_hash": _sha256_json(leaderboard_payload),
        "performance_history_hash": _sha256_json(history_payload),
        "scoring_logic_version": "replay_directional_v1",
        "decision_context_schema_version": "agent_arena.agent_decision_context.v1",
        "reproducibility_note": "Deterministic replay simulation only. No live execution, no custody, no profitability claims.",
        "paths": {
            "dataset_path": str(dataset_path),
            "run_result_path": str(run_result_path),
            "leaderboard_path": str(leaderboard_path),
            "performance_history_path": str(performance_history_path),
        },
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return {
        "dataset": dataset,
        "run_result": run_result,
        "leaderboard": leaderboard_payload,
        "performance_history": history_payload,
        "manifest": manifest,
    }
