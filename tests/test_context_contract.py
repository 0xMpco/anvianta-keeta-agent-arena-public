from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.validators.context_validator import forbidden_context_field_names


FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "market_context_fixture_v1.jsonl"


def fixture_rows() -> list[dict]:
    assert FIXTURE_PATH.exists(), "Run bin/agent-arena-build-context-fixture first"
    return [json.loads(line) for line in FIXTURE_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_market_context_v1_validates_fixture_rows() -> None:
    rows = fixture_rows()
    assert 3 <= len(rows) <= 5
    for row in rows:
        context = MarketContextV1.model_validate(row)
        assert context.schema_version == "agent_arena.market_context.v1"
        assert context.data_quality.lookahead_guard is True
        assert context.source_ref.source_project == "trading_core"


def test_forbidden_context_fields_not_present_in_fixture_output() -> None:
    for row in fixture_rows():
        assert forbidden_context_field_names(row) == []
        forbidden_examples = {
            "base_return_1",
            "rolling_return_12",
            "future_return",
            "realized_pnl",
            "broker_order_id",
            "wallet_balance",
            "api_key",
        }
        assert forbidden_examples.isdisjoint(row.keys())


def test_market_context_rejects_forbidden_fields() -> None:
    row = fixture_rows()[0]
    row["future_return"] = 0.1
    with pytest.raises(ValueError):
        MarketContextV1.model_validate(row)
