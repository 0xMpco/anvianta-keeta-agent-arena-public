from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.kernel.context_loader import DEFAULT_TRADING_CORE_CONTEXT_ROWS
from agent_arena.kernel.replay_window import build_replay_window
from agent_arena.storage.jsonl_store import read_jsonl
from agent_arena.validators.context_validator import forbidden_context_field_names


def test_builds_10_row_replay_window(tmp_path: Path) -> None:
    out = tmp_path / "replay.jsonl"
    meta = tmp_path / "meta.json"
    m = build_replay_window(
        source_path=DEFAULT_TRADING_CORE_CONTEXT_ROWS,
        rows=10,
        start_index=0,
        symbol="BTCUSDT",
        output_path=out,
        metadata_path=meta,
    )
    rows = read_jsonl(out)
    assert len(rows) == 10
    assert m["row_count_written"] == 10
    assert json.loads(meta.read_text(encoding="utf-8"))["row_count_written"] == 10
    for row in rows:
        MarketContextV1.model_validate(row)
        assert not forbidden_context_field_names(row)


def test_metadata_counts_and_determinism(tmp_path: Path) -> None:
    out1 = tmp_path / "r1.jsonl"
    meta1 = tmp_path / "m1.json"
    out2 = tmp_path / "r2.jsonl"
    meta2 = tmp_path / "m2.json"
    m1 = build_replay_window(
        source_path=DEFAULT_TRADING_CORE_CONTEXT_ROWS,
        rows=10,
        start_index=5,
        symbol="BTCUSDT",
        output_path=out1,
        metadata_path=meta1,
    )
    m2 = build_replay_window(
        source_path=DEFAULT_TRADING_CORE_CONTEXT_ROWS,
        rows=10,
        start_index=5,
        symbol="BTCUSDT",
        output_path=out2,
        metadata_path=meta2,
    )
    assert read_jsonl(out1) == read_jsonl(out2)
    assert m1["context_ids"] == m2["context_ids"]
    assert m1["row_count_requested"] == 10
    assert m1["row_count_written"] == 10


def test_invalid_rows_or_start_index_fail_clearly(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="rows must be > 0"):
        build_replay_window(
            source_path=DEFAULT_TRADING_CORE_CONTEXT_ROWS,
            rows=0,
            start_index=0,
            output_path=tmp_path / "x.jsonl",
            metadata_path=tmp_path / "x.json",
        )
    with pytest.raises(ValueError, match="start_index must be >= 0"):
        build_replay_window(
            source_path=DEFAULT_TRADING_CORE_CONTEXT_ROWS,
            rows=10,
            start_index=-1,
            output_path=tmp_path / "x2.jsonl",
            metadata_path=tmp_path / "x2.json",
        )

