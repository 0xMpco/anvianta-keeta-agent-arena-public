from __future__ import annotations

import json
from pathlib import Path

from agent_arena.kernel.paper_round import run_paper_round
from agent_arena.paper.execution import PaperExecutionConfig
from agent_arena.storage.jsonl_store import append_jsonl, read_jsonl


FIXTURE_CONTEXTS = Path(__file__).resolve().parent / "fixtures" / "market_context_fixture_v1.jsonl"


def _decision_payload(*, agent_id: str, context_id: str, action: str, target_exposure: float, payload_hash: str) -> dict:
    return {
        "record_version": "agent_arena.decision_record.v1",
        "ingested_at": "2026-05-07T00:00:00Z",
        "decision": {
            "schema_version": "agent_arena.agent_decision.v1",
            "agent_id": agent_id,
            "context_id": context_id,
            "action": action,
            "confidence": 0.7,
            "target_exposure": target_exposure,
            "reasoning": "Deterministic test decision.",
            "feature_refs_used": ["canonical_trend_label"],
            "created_at": "2026-05-07T00:00:00Z",
            "payload_hash": payload_hash,
            "sdk_version": "test",
        },
    }


def _context_ids() -> list[str]:
    rows = [json.loads(line) for line in FIXTURE_CONTEXTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [str(row["context_id"]) for row in rows]


def test_round_long_short_no_trade_and_pending(tmp_path: Path) -> None:
    decisions = tmp_path / "decisions.jsonl"
    ids = _context_ids()
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[0], action="LONG", target_exposure=0.3, payload_hash="h1"))
    append_jsonl(decisions, _decision_payload(agent_id="a2", context_id=ids[1], action="SHORT", target_exposure=-0.2, payload_hash="h2"))
    append_jsonl(decisions, _decision_payload(agent_id="a3", context_id=ids[2], action="NO_TRADE", target_exposure=0.0, payload_hash="h3"))
    append_jsonl(decisions, _decision_payload(agent_id="a4", context_id=ids[-1], action="LONG", target_exposure=0.2, payload_hash="h4"))

    out = run_paper_round(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_path=decisions,
        config=PaperExecutionConfig(fee_bps=0.0, slippage_bps=0.0),
    )
    assert any(order.status == "FILLED" and order.decision_action == "LONG" for order in out.orders)
    assert any(order.status == "FILLED" and order.decision_action == "SHORT" for order in out.orders)
    assert any(order.status == "NO_ACTION" and order.decision_action == "NO_TRADE" for order in out.orders)
    assert any(order.status == "PENDING_NO_NEXT_CONTEXT" for order in out.orders)
    assert len(out.fills) == 2


def test_close_closes_position(tmp_path: Path) -> None:
    decisions = tmp_path / "decisions_close.jsonl"
    ids = _context_ids()
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[0], action="LONG", target_exposure=0.3, payload_hash="hc1"))
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[1], action="CLOSE", target_exposure=0.0, payload_hash="hc2"))
    out = run_paper_round(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_path=decisions,
        config=PaperExecutionConfig(fee_bps=0.0, slippage_bps=0.0),
    )
    assert len(out.fills) == 2
    assert out.fills[-1].side == "CLOSE"
    agent = next(item for item in out.result.agents if item["agent_id"] == "a1")
    assert agent["position_side"] == "FLAT"


def test_exposure_above_max_is_clamped(tmp_path: Path) -> None:
    decisions = tmp_path / "decisions_clamp.jsonl"
    ids = _context_ids()
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[0], action="LONG", target_exposure=0.99, payload_hash="hx1"))
    out = run_paper_round(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_path=decisions,
        config=PaperExecutionConfig(max_exposure=0.4),
    )
    order = out.orders[0]
    assert order.status == "CLAMPED_AND_FILLED"
    assert order.clamped_exposure == 0.4


def test_repeated_run_same_inputs_same_result(tmp_path: Path) -> None:
    decisions = tmp_path / "decisions_repeat.jsonl"
    ids = _context_ids()
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[0], action="LONG", target_exposure=0.2, payload_hash="hr1"))
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[1], action="SHORT", target_exposure=-0.2, payload_hash="hr2"))
    cfg = PaperExecutionConfig(fee_bps=1.0, slippage_bps=0.5, max_exposure=0.5)
    out_a = run_paper_round(context_fixture_path=FIXTURE_CONTEXTS, decisions_path=decisions, config=cfg)
    out_b = run_paper_round(context_fixture_path=FIXTURE_CONTEXTS, decisions_path=decisions, config=cfg)
    assert out_a.result.round_id == out_b.result.round_id
    assert out_a.result.model_dump(mode="json") == out_b.result.model_dump(mode="json")


def test_append_only_outputs_valid_jsonl(tmp_path: Path) -> None:
    decisions = tmp_path / "decisions_append.jsonl"
    ids = _context_ids()
    append_jsonl(decisions, _decision_payload(agent_id="a1", context_id=ids[0], action="LONG", target_exposure=0.2, payload_hash="ha1"))
    out = run_paper_round(context_fixture_path=FIXTURE_CONTEXTS, decisions_path=decisions, config=PaperExecutionConfig())
    orders_path = tmp_path / "orders.jsonl"
    fills_path = tmp_path / "fills.jsonl"
    snaps_path = tmp_path / "snaps.jsonl"
    for order in out.orders:
        append_jsonl(orders_path, order.model_dump(mode="json"))
    for fill in out.fills:
        append_jsonl(fills_path, fill.model_dump(mode="json"))
    for snap in out.snapshots:
        append_jsonl(snaps_path, snap.model_dump(mode="json"))
    assert len(read_jsonl(orders_path)) == len(out.orders)
    assert len(read_jsonl(fills_path)) == len(out.fills)
    assert len(read_jsonl(snaps_path)) == len(out.snapshots)

