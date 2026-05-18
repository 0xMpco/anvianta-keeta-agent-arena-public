from __future__ import annotations

from pathlib import Path

from scripts.openclaw_real_agent_spike import run_openclaw_connection_spike, validate_decision_schema


def test_spike_context_is_bounded_and_no_lookahead(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.jsonl"
    fixture.write_text(
        "\n".join(
            [
                '{"ts":"2026-05-11T12:00:00Z","close":100}',
                '{"ts":"2026-05-11T12:15:00Z","close":101}',
                '{"ts":"2026-05-11T12:30:00Z","close":102}',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    payload = run_openclaw_connection_spike(fixture_path=fixture, max_candles=2)
    assert len(payload["context"]["replay_window"]) == 2
    assert payload["context"]["replay_safe"]["future_candles_exposed"] is False
    assert payload["context"]["replay_safe"]["hidden_labels_exposed"] is False


def test_invalid_action_rejected() -> None:
    failures = validate_decision_schema(
        {
            "agent_id": "a",
            "round_id": "r",
            "market_id": "m",
            "action": "SELL_ALL",
            "confidence": 0.5,
            "reasoning": "x",
        },
        {"allowed_actions": ["BUY_YES", "BUY_NO", "HOLD"]},
    )
    assert "invalid_action" in failures
