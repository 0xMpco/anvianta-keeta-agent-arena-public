from __future__ import annotations

import json
from pathlib import Path

from agent_arena.kernel.historical_replay_tournament import (
    build_historical_replay_dataset,
    run_historical_replay_tournament,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE_CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"


def test_build_historical_replay_dataset_v1_shape(tmp_path: Path) -> None:
    dataset_path = tmp_path / "btc_replay_dataset_v1.json"
    dataset = build_historical_replay_dataset(
        source_contexts_path=SOURCE_CONTEXTS,
        output_dataset_path=dataset_path,
        symbol="BTC",
        timeframe="15m",
        max_rounds=20,
    )
    assert dataset["schema_version"] == "agent_arena.historical_replay_dataset.v1"
    assert dataset["dataset_id"] == "btc_replay_dataset_v1"
    assert dataset["symbol"] == "BTC"
    assert dataset["timeframe"] == "15m"
    assert len(dataset["rounds"]) >= 1
    assert len(dataset["rounds"]) <= 20
    first = dataset["rounds"][0]
    assert "market_context" in first
    assert "future_outcome" in first
    assert first["future_outcome"]["direction"] in {"UP", "DOWN", "FLAT"}
    assert "timeframe_intelligence" in first["market_context"]
    assert "cross_timeframe_alignment" in first["market_context"]


def test_run_historical_replay_tournament_is_deterministic(tmp_path: Path) -> None:
    dataset_path = tmp_path / "btc_replay_dataset_v1.json"
    build_historical_replay_dataset(
        source_contexts_path=SOURCE_CONTEXTS,
        output_dataset_path=dataset_path,
        symbol="BTC",
        timeframe="15m",
        max_rounds=25,
    )
    outputs_a = run_historical_replay_tournament(
        dataset_path=dataset_path,
        leaderboard_path=tmp_path / "leaderboard_a.json",
        performance_history_path=tmp_path / "history_a.json",
        run_result_path=tmp_path / "run_a.json",
        manifest_path=tmp_path / "manifest_a.json",
    )
    outputs_b = run_historical_replay_tournament(
        dataset_path=dataset_path,
        leaderboard_path=tmp_path / "leaderboard_b.json",
        performance_history_path=tmp_path / "history_b.json",
        run_result_path=tmp_path / "run_b.json",
        manifest_path=tmp_path / "manifest_b.json",
    )
    assert outputs_a["leaderboard"]["rows"] == outputs_b["leaderboard"]["rows"]
    assert outputs_a["performance_history"]["rows"] == outputs_b["performance_history"]["rows"]
    assert outputs_a["manifest"]["dataset_hash"] == outputs_b["manifest"]["dataset_hash"]
    assert outputs_a["manifest"]["leaderboard_hash"] == outputs_b["manifest"]["leaderboard_hash"]
    assert outputs_a["run_result"]["allowed_actions"] == ["BUY_YES", "BUY_NO", "HOLD"]


def test_replay_decisions_use_constrained_actions_only(tmp_path: Path) -> None:
    dataset_path = tmp_path / "btc_replay_dataset_v1.json"
    build_historical_replay_dataset(
        source_contexts_path=SOURCE_CONTEXTS,
        output_dataset_path=dataset_path,
        symbol="BTC",
        timeframe="15m",
        max_rounds=10,
    )
    outputs = run_historical_replay_tournament(
        dataset_path=dataset_path,
        leaderboard_path=tmp_path / "leaderboard.json",
        performance_history_path=tmp_path / "history.json",
        run_result_path=tmp_path / "run.json",
        manifest_path=tmp_path / "manifest.json",
    )
    actions = {row["action"] for row in outputs["run_result"]["decisions"]}
    assert actions.issubset({"BUY_YES", "BUY_NO", "HOLD"})
    manifest_file = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest_file["schema_version"] == "agent_arena.historical_replay_manifest.v1"
