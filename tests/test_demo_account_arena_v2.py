from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from agent_arena.contracts.demo_account_v1 import DemoAccountActionV1, DemoAccountRiskConfigV1
from agent_arena.kernel.paper_round import run_paper_round
from agent_arena.paper.demo_account_arena_v2 import DemoAccountArenaV2Engine
from agent_arena.paper.execution import PaperExecutionConfig
from agent_arena.storage.jsonl_store import append_jsonl
from scripts.run_demo_account_arena_v2 import run_demo_account_arena_v2


FIXTURE_CONTEXTS = Path(__file__).resolve().parent / "fixtures" / "market_context_fixture_v1.jsonl"


def _t(offset: int) -> datetime:
    return datetime(2026, 5, 7, 9, 0, 0, tzinfo=UTC) + timedelta(minutes=offset)


def _engine() -> DemoAccountArenaV2Engine:
    cfg = DemoAccountRiskConfigV1(
        initial_balance=Decimal("10000"),
        fee_bps=0.0,
        slippage_bps=0.0,
        max_exposure_notional=Decimal("2500"),
        max_drawdown_pct=0.5,
        allowed_markets=["BTCUSDT"],
        episode_start=_t(0),
        episode_end=_t(120),
        allow_negative_cash=False,
        max_actions_per_episode=100,
    )
    return DemoAccountArenaV2Engine(risk_config_by_agent={"agt1": cfg, "agt2": cfg})


def _action(agent_id: str, action_id: str, action: str, *, quantity: Decimal | None = None, ts: datetime, **kwargs) -> DemoAccountActionV1:
    payload = {
        "action_id": action_id,
        "agent_id": agent_id,
        "market": "BTCUSDT",
        "action": action,
        "submitted_at": ts,
    }
    if quantity is not None:
        payload["quantity"] = quantity
    payload.update(kwargs)
    return DemoAccountActionV1(**payload)


def test_open_long_position() -> None:
    engine = _engine()
    out = engine.process_action(
        action=_action("agt1", "act001", "OPEN_LONG", quantity=Decimal("10"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    assert out.fill.status == "FILLED"
    pos = engine.accounts["agt1"].positions["BTCUSDT"]
    assert pos.side == "LONG"
    assert pos.quantity == Decimal("10")


def test_open_short_position() -> None:
    engine = _engine()
    out = engine.process_action(
        action=_action("agt1", "act002", "OPEN_SHORT", quantity=Decimal("7"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    assert out.fill.status == "FILLED"
    pos = engine.accounts["agt1"].positions["BTCUSDT"]
    assert pos.side == "SHORT"
    assert pos.quantity == Decimal("7")


def test_increase_position() -> None:
    engine = _engine()
    engine.process_action(
        action=_action("agt1", "act010", "OPEN_LONG", quantity=Decimal("10"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    out = engine.process_action(
        action=_action("agt1", "act011", "INCREASE", quantity=Decimal("5"), ts=_t(2)),
        market_prices={"BTCUSDT": Decimal("101")},
    )
    assert out.fill.status == "FILLED"
    assert engine.accounts["agt1"].positions["BTCUSDT"].quantity == Decimal("15")


def test_reduce_position() -> None:
    engine = _engine()
    engine.process_action(
        action=_action("agt1", "act020", "OPEN_LONG", quantity=Decimal("10"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    out = engine.process_action(
        action=_action("agt1", "act021", "REDUCE", quantity=Decimal("4"), ts=_t(2)),
        market_prices={"BTCUSDT": Decimal("102")},
    )
    assert out.fill.status == "FILLED"
    assert engine.accounts["agt1"].positions["BTCUSDT"].quantity == Decimal("6")
    assert engine.accounts["agt1"].realized_pnl > Decimal("0")


def test_close_position() -> None:
    engine = _engine()
    engine.process_action(
        action=_action("agt1", "act030", "OPEN_SHORT", quantity=Decimal("6"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    out = engine.process_action(
        action=_action("agt1", "act031", "CLOSE", ts=_t(2)),
        market_prices={"BTCUSDT": Decimal("95")},
    )
    assert out.fill.status == "FILLED"
    assert "BTCUSDT" not in engine.accounts["agt1"].positions


def test_hold_action() -> None:
    engine = _engine()
    out = engine.process_action(
        action=_action("agt1", "act040", "HOLD", ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    assert out.fill.status == "NO_OP"
    assert engine.accounts["agt1"].activity_count == 1


def test_reject_over_max_exposure() -> None:
    engine = _engine()
    out = engine.process_action(
        action=_action("agt1", "act050", "OPEN_LONG", quantity=Decimal("30"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    assert out.fill.status == "REJECTED"
    assert out.fill.rejection_code == "MAX_EXPOSURE_EXCEEDED"


def test_account_isolation_between_agents() -> None:
    engine = _engine()
    engine.process_action(
        action=_action("agt1", "act060", "OPEN_LONG", quantity=Decimal("5"), ts=_t(1)),
        market_prices={"BTCUSDT": Decimal("100")},
    )
    a2 = engine.accounts["agt2"]
    assert a2.positions == {}
    assert a2.cash_balance == Decimal("10000")
    assert a2.equity == Decimal("10000")


def test_deterministic_repeated_run_output() -> None:
    first = run_demo_account_arena_v2()
    second = run_demo_account_arena_v2()
    assert first == second


def _context_ids() -> list[str]:
    import json

    rows = [json.loads(line) for line in FIXTURE_CONTEXTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [str(row["context_id"]) for row in rows]


def test_signal_arena_v1_still_works() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as td:
        decisions = Path(td) / "decisions_v1_check.jsonl"
        ids = _context_ids()
        append_jsonl(
            decisions,
            {
                "record_version": "agent_arena.decision_record.v1",
                "ingested_at": "2026-05-07T00:00:00Z",
                "decision": {
                    "schema_version": "agent_arena.agent_decision.v1",
                    "agent_id": "compat_agent",
                    "context_id": ids[0],
                    "action": "LONG",
                    "confidence": 0.8,
                    "target_exposure": 0.2,
                    "reasoning": "compat check",
                    "feature_refs_used": ["canonical_trend_label"],
                    "created_at": "2026-05-07T00:00:00Z",
                    "payload_hash": "compat_hash",
                    "sdk_version": "test",
                },
            },
        )
        out = run_paper_round(
            context_fixture_path=FIXTURE_CONTEXTS,
            decisions_path=decisions,
            config=PaperExecutionConfig(fee_bps=0.0, slippage_bps=0.0),
        )
    assert len(out.orders) == 1
    assert out.orders[0].status in {"FILLED", "CLAMPED_AND_FILLED"}
