from __future__ import annotations

from pathlib import Path

from agent_arena.contracts.statistical_confidence import StatisticalConfidenceV1

ROOT = Path(__file__).resolve().parents[1]


def test_statistical_confidence_contract_parses() -> None:
    row = StatisticalConfidenceV1(
        sample_size=12,
        completed_rounds=12,
        win_rate=None,
        average_score=52.0,
        score_volatility=0.2,
        drawdown_proxy=None,
        confidence_band="moderate",
        confidence_level="low",
        min_rounds_met=False,
        insufficient_sample_warning="Statistically limited",
        verified_vs_experimental_flag="experimental",
    )
    assert row.schema_version == "agent_arena.statistical_confidence.v1"


def test_statistical_confidence_spec_contains_required_fields() -> None:
    path = ROOT / "docs" / "leaderboard" / "STATISTICAL_CONFIDENCE_LAYER_SPEC_V1.md"
    text = path.read_text(encoding="utf-8")
    required = [
        "sample_size",
        "completed_rounds",
        "win_rate",
        "average_score",
        "score_volatility",
        "drawdown_proxy",
        "confidence_band",
        "confidence_level",
        "min_rounds_met",
        "insufficient_sample_warning",
        "verified_vs_experimental_flag",
    ]
    for field in required:
        assert field in text
