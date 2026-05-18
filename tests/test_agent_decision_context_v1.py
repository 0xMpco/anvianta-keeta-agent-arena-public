from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agent_arena.contracts.agent_decision_context import AgentDecisionContextV1, build_agent_decision_context
from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.kernel.historical_replay_tournament import build_historical_replay_dataset, run_historical_replay_tournament
from agent_arena.kernel.decision_intake import DecisionIntake


ROOT = Path(__file__).resolve().parents[1]
SOURCE_CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"


def _first_context() -> MarketContextV1:
    first = SOURCE_CONTEXTS.read_text(encoding="utf-8").splitlines()[0]
    return MarketContextV1.model_validate(json.loads(first))


def test_decision_context_schema_marks_missing_indicators_unavailable() -> None:
    ctx = build_agent_decision_context(
        _first_context(),
        round_id="round_schema_test",
        replay_window_id="fixture_window",
        allowed_actions=["BUY_YES", "BUY_NO", "HOLD"],
    )
    assert ctx.schema_version == "agent_arena.agent_decision_context.v1"
    assert ctx.technical_indicators.rsi14.status == "unavailable"
    assert ctx.technical_indicators.rsi14.value is None
    assert ctx.technical_indicators.macd_histogram.status == "unavailable"
    assert ctx.technical_indicators.ema20.status == "unavailable"
    assert ctx.technical_indicators.ema50.status == "unavailable"
    assert "rsi14_unavailable" in ctx.risk_flags


def test_no_lookahead_boundary_rejects_future_visible_candle() -> None:
    payload = build_agent_decision_context(
        _first_context(),
        round_id="round_boundary_test",
        replay_window_id="fixture_window",
        allowed_actions=["BUY_YES", "BUY_NO", "HOLD"],
    ).model_dump(mode="json")
    payload["no_lookahead_boundary"]["latest_visible_candle_timestamp"] = "2099-01-01T00:00:00Z"
    with pytest.raises(ValidationError):
        AgentDecisionContextV1.model_validate(payload)


def test_replay_dataset_embeds_decision_context_without_future_outcome(tmp_path: Path) -> None:
    dataset = build_historical_replay_dataset(
        source_contexts_path=SOURCE_CONTEXTS,
        output_dataset_path=tmp_path / "dataset.json",
        symbol="BTC",
        timeframe="15m",
        max_rounds=3,
    )
    first = dataset["rounds"][0]
    decision_context = AgentDecisionContextV1.model_validate(first["agent_decision_context"])
    assert decision_context.no_lookahead_boundary.round_id == first["round_id"]
    assert "future_outcome" not in json.dumps(first["agent_decision_context"], sort_keys=True)
    assert decision_context.allowed_actions == ["BUY_YES", "BUY_NO", "HOLD"]


def test_replay_tournament_exports_decision_context_deterministically(tmp_path: Path) -> None:
    dataset_path = tmp_path / "dataset.json"
    build_historical_replay_dataset(
        source_contexts_path=SOURCE_CONTEXTS,
        output_dataset_path=dataset_path,
        symbol="BTC",
        timeframe="15m",
        max_rounds=5,
    )
    a = run_historical_replay_tournament(
        dataset_path=dataset_path,
        leaderboard_path=tmp_path / "leaderboard_a.json",
        performance_history_path=tmp_path / "history_a.json",
        run_result_path=tmp_path / "run_a.json",
        manifest_path=tmp_path / "manifest_a.json",
    )
    b = run_historical_replay_tournament(
        dataset_path=dataset_path,
        leaderboard_path=tmp_path / "leaderboard_b.json",
        performance_history_path=tmp_path / "history_b.json",
        run_result_path=tmp_path / "run_b.json",
        manifest_path=tmp_path / "manifest_b.json",
    )
    assert a["run_result"]["decision_context_schema_version"] == "agent_arena.agent_decision_context.v1"
    assert a["run_result"]["decisions"] == b["run_result"]["decisions"]


def test_decision_intake_record_includes_context_artifact(tmp_path: Path) -> None:
    output = tmp_path / "decisions.jsonl"
    intake = DecisionIntake(context_fixture_path=SOURCE_CONTEXTS, decisions_output_path=output)
    source = _first_context()
    record = intake.submit(
        {
            "agent_id": "ctx_agent",
            "context_id": source.context_id,
            "action": "NO_TRADE",
            "confidence": 0.2,
            "target_exposure": 0,
            "reasoning": "No trade while context indicators are incomplete.",
            "feature_refs_used": [],
            "created_at": "2026-01-29T11:25:01Z",
            "signing_algorithm": "LEGACY_UNSIGNED_DEMO_ONLY",
        }
    )
    context = AgentDecisionContextV1.model_validate(record["agent_decision_context"])
    assert context.confidence.value == 0.2
    assert context.confidence_band == "low"
    assert context.operator_metadata["runtime_surface"] == "decision_intake"
