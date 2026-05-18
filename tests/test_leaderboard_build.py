from __future__ import annotations

from pathlib import Path

from agent_arena.kernel.leaderboard import build_leaderboard


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "runtime" / "agents" / "agents_v1.json"
PAPER_RESULT = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"
SNAPSHOTS = ROOT / "runtime" / "paper_ledger" / "account_snapshots_v1.jsonl"
ORDERS = ROOT / "runtime" / "paper_ledger" / "orders_v1.jsonl"
FILLS = ROOT / "runtime" / "paper_ledger" / "fills_v1.jsonl"


def test_leaderboard_ranks_by_score() -> None:
    payload = build_leaderboard(
        registry_path=REGISTRY,
        paper_round_result_path=PAPER_RESULT,
        snapshots_path=SNAPSHOTS,
        orders_path=ORDERS,
        fills_path=FILLS,
    )
    rows = payload["rows"]
    assert rows == sorted(
        rows,
        key=lambda row: (
            not bool(row["is_trading_activity_eligible"]),
            -row["activity_adjusted_score"],
            -row["score"],
            -row["final_equity"],
            row["agent_id"],
        ),
    )
    assert all("activity_adjusted_score" in row for row in rows)
    assert all("trade_activity_rate" in row for row in rows)


def test_no_trade_agent_equity_unchanged() -> None:
    payload = build_leaderboard(
        registry_path=REGISTRY,
        paper_round_result_path=PAPER_RESULT,
        snapshots_path=SNAPSHOTS,
        orders_path=ORDERS,
        fills_path=FILLS,
    )
    row = next(item for item in payload["rows"] if item["agent_id"] == "sample_agent_no_trade")
    assert abs(float(row["final_equity"]) - 10000.0) < 1e-9


def test_repeated_build_is_deterministic() -> None:
    payload_a = build_leaderboard(
        registry_path=REGISTRY,
        paper_round_result_path=PAPER_RESULT,
        snapshots_path=SNAPSHOTS,
        orders_path=ORDERS,
        fills_path=FILLS,
    )
    payload_b = build_leaderboard(
        registry_path=REGISTRY,
        paper_round_result_path=PAPER_RESULT,
        snapshots_path=SNAPSHOTS,
        orders_path=ORDERS,
        fills_path=FILLS,
    )
    assert payload_a["rows"] == payload_b["rows"]
    assert payload_a["round_id"] == payload_b["round_id"]
