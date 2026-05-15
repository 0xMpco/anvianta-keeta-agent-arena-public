from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.kernel.round_manifest import build_round_manifest


ROOT = Path(__file__).resolve().parents[1]
CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"
DECISIONS = ROOT / "runtime" / "decisions" / "decisions_v1.jsonl"
ORDERS = ROOT / "runtime" / "paper_ledger" / "orders_v1.jsonl"
FILLS = ROOT / "runtime" / "paper_ledger" / "fills_v1.jsonl"
SNAPSHOTS = ROOT / "runtime" / "paper_ledger" / "account_snapshots_v1.jsonl"
REGISTRY = ROOT / "runtime" / "agents" / "agents_v1.json"
LEADERBOARD = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
PAPER_RESULT = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"


def _build() -> object:
    return build_round_manifest(
        context_fixture_path=CONTEXTS,
        decisions_path=DECISIONS,
        orders_path=ORDERS,
        fills_path=FILLS,
        account_snapshots_path=SNAPSHOTS,
        agent_registry_path=REGISTRY,
        leaderboard_path=LEADERBOARD,
        paper_round_result_path=PAPER_RESULT,
        config={"fee_bps": 2.0, "slippage_bps": 1.0, "mode": "SIGNAL_ARENA_V1"},
    )


def test_manifest_contains_all_required_hashes() -> None:
    m = _build()
    assert m.context_fixture_sha256.startswith("sha256:")
    assert m.decisions_sha256.startswith("sha256:")
    assert m.orders_sha256.startswith("sha256:")
    assert m.fills_sha256.startswith("sha256:")
    assert m.account_snapshots_sha256.startswith("sha256:")
    assert m.agent_registry_sha256.startswith("sha256:")
    assert m.leaderboard_sha256.startswith("sha256:")
    assert m.config_sha256.startswith("sha256:")
    assert m.round_manifest_hash.startswith("sha256:")


def test_missing_required_artifact_fails_clearly(tmp_path: Path) -> None:
    missing = tmp_path / "missing.jsonl"
    with pytest.raises(FileNotFoundError):
        build_round_manifest(
            context_fixture_path=CONTEXTS,
            decisions_path=missing,
            orders_path=ORDERS,
            fills_path=FILLS,
            account_snapshots_path=SNAPSHOTS,
            agent_registry_path=REGISTRY,
            leaderboard_path=LEADERBOARD,
            paper_round_result_path=PAPER_RESULT,
            config={},
        )


def test_repeated_manifest_build_same_hash() -> None:
    a = _build()
    b = _build()
    assert a.round_manifest_hash == b.round_manifest_hash

