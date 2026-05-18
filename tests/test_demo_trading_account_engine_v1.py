from __future__ import annotations

import ast
import importlib
import socket
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from agent_arena.contracts.demo_trading_account_v1 import DemoTradingActionRequest, DemoTradingRiskLimits
from agent_arena.demo_trading.account_engine import DemoTradingAccountEngine
from scripts.run_demo_trading_account_engine_demo import ARTIFACT_DIR, run_demo_trading_account_engine_demo


def _ts(offset_min: int) -> datetime:
    return datetime(2026, 5, 11, 9, 0, 0, tzinfo=UTC) + timedelta(minutes=offset_min)


def _engine(
    *,
    fee_bps: float = 0.0,
    slippage_bps: float = 0.0,
    max_exposure: Decimal = Decimal("5000"),
    max_leverage: Decimal = Decimal("10"),
    max_drawdown: float = 0.5,
) -> DemoTradingAccountEngine:
    limits = DemoTradingRiskLimits(
        initial_balance=Decimal("10000"),
        fee_bps=fee_bps,
        slippage_bps=slippage_bps,
        max_exposure_notional=max_exposure,
        max_leverage=max_leverage,
        max_drawdown_pct=max_drawdown,
        allowed_markets=["BTCUSDT"],
        allow_negative_balance=False,
    )
    prices = {
        "BTCUSDT": {
            _ts(1): Decimal("100"),
            _ts(2): Decimal("110"),
            _ts(3): Decimal("90"),
            _ts(4): Decimal("95"),
        }
    }
    return DemoTradingAccountEngine(
        risk_limits_by_agent={"agent_a": limits, "agent_b": limits},
        price_fixtures=prices,
    )


def _req(
    agent: str,
    action: str,
    ts: datetime,
    *,
    qty: Decimal | None = None,
    stop: Decimal | None = None,
    take: Decimal | None = None,
) -> DemoTradingActionRequest:
    payload = {
        "agent_id": agent,
        "market": "BTCUSDT",
        "action": action,
        "submitted_at": ts,
    }
    if qty is not None:
        payload["quantity"] = qty
    if stop is not None:
        payload["stop_loss_price"] = stop
    if take is not None:
        payload["take_profit_price"] = take
    return DemoTradingActionRequest(**payload)


def test_account_initialization_deterministic() -> None:
    first = _engine().accounts["agent_a"].model_dump(mode="json")
    second = _engine().accounts["agent_a"].model_dump(mode="json")
    assert first == second


def test_open_long_creates_position() -> None:
    engine = _engine()
    out = engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("5")))
    assert out.order.status == "FILLED"
    assert out.fill is not None
    assert out.fill.side == "BUY"
    positions = [p for p in engine.snapshots[-1].open_positions if p.market == "BTCUSDT"]
    assert positions[0].side == "LONG"
    assert positions[0].quantity == Decimal("5")


def test_open_short_creates_position() -> None:
    engine = _engine()
    out = engine.process_action(request=_req("agent_a", "OPEN_SHORT", _ts(1), qty=Decimal("4")))
    assert out.order.status == "FILLED"
    assert out.fill is not None
    assert out.fill.side == "SELL"
    positions = [p for p in engine.snapshots[-1].open_positions if p.market == "BTCUSDT"]
    assert positions[0].side == "SHORT"
    assert positions[0].quantity == Decimal("4")


def test_increase_increases_exposure() -> None:
    engine = _engine()
    engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("2")))
    before = engine.accounts["agent_a"].exposure_notional
    engine.process_action(request=_req("agent_a", "INCREASE", _ts(2), qty=Decimal("3")))
    after = engine.accounts["agent_a"].exposure_notional
    assert after > before


def test_reduce_partially_closes_position() -> None:
    engine = _engine()
    engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("10")))
    out = engine.process_action(request=_req("agent_a", "REDUCE", _ts(2), qty=Decimal("4")))
    assert out.order.status == "FILLED"
    pos = [p for p in engine.snapshots[-1].open_positions if p.market == "BTCUSDT"][0]
    assert pos.quantity == Decimal("6")


def test_close_closes_position() -> None:
    engine = _engine()
    engine.process_action(request=_req("agent_a", "OPEN_SHORT", _ts(1), qty=Decimal("7")))
    out = engine.process_action(request=_req("agent_a", "CLOSE", _ts(2)))
    assert out.order.status == "FILLED"
    assert engine.snapshots[-1].open_positions == []


def test_hold_creates_no_fill() -> None:
    engine = _engine()
    out = engine.process_action(request=_req("agent_a", "HOLD", _ts(1)))
    assert out.order.status == "NO_FILL"
    assert out.fill is None


def test_set_stop_loss_updates_stop() -> None:
    engine = _engine()
    engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("2")))
    out = engine.process_action(request=_req("agent_a", "SET_STOP_LOSS", _ts(2), stop=Decimal("95")))
    assert out.order.status == "NO_FILL"
    pos = [p for p in engine.snapshots[-1].open_positions if p.market == "BTCUSDT"][0]
    assert pos.stop_loss_price == Decimal("95")


def test_set_take_profit_updates_take_profit() -> None:
    engine = _engine()
    engine.process_action(request=_req("agent_a", "OPEN_SHORT", _ts(1), qty=Decimal("2")))
    out = engine.process_action(request=_req("agent_a", "SET_TAKE_PROFIT", _ts(2), take=Decimal("90")))
    assert out.order.status == "NO_FILL"
    pos = [p for p in engine.snapshots[-1].open_positions if p.market == "BTCUSDT"][0]
    assert pos.take_profit_price == Decimal("90")


def test_fees_and_slippage_deterministic() -> None:
    engine = _engine(fee_bps=10.0, slippage_bps=10.0)
    first = engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("2")))
    second_engine = _engine(fee_bps=10.0, slippage_bps=10.0)
    second = second_engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("2")))
    assert first.fill is not None
    assert second.fill is not None
    assert first.fill.fill_price == second.fill.fill_price == Decimal("100.10000000")
    assert first.fill.fee_paid == second.fill.fee_paid == Decimal("0.20020000")


def test_realized_unrealized_pnl_correct() -> None:
    engine = _engine(fee_bps=0.0, slippage_bps=0.0)
    engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("10")))
    hold = engine.process_action(request=_req("agent_a", "HOLD", _ts(2)))
    assert hold.snapshot.unrealized_pnl == Decimal("100.00000000")
    reduce = engine.process_action(request=_req("agent_a", "REDUCE", _ts(2), qty=Decimal("4")))
    assert reduce.fill is not None
    assert reduce.fill.realized_pnl_delta == Decimal("40.00000000")
    assert engine.accounts["agent_a"].realized_pnl == Decimal("40.00000000")
    assert engine.accounts["agent_a"].unrealized_pnl == Decimal("60.00000000")


def test_max_exposure_gate_blocks_oversize_order() -> None:
    engine = _engine(max_exposure=Decimal("500"))
    out = engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("10")))
    assert out.order.status == "REJECTED"
    assert out.order.rejection_code == "MAX_EXPOSURE_EXCEEDED"


def test_max_drawdown_gate_blocks_unsafe_account() -> None:
    engine = _engine(max_drawdown=0.05, max_exposure=Decimal("50000"))
    engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("100")))
    engine.process_action(request=_req("agent_a", "HOLD", _ts(3)))
    assert engine.accounts["agent_a"].status == "RISK_LOCKED_MAX_DRAWDOWN"
    out = engine.process_action(request=_req("agent_a", "OPEN_SHORT", _ts(4), qty=Decimal("1")))
    assert out.order.status == "REJECTED"
    assert out.order.rejection_code == "MAX_DRAWDOWN_LOCKED"


def test_ledger_append_only() -> None:
    engine = _engine()
    first = engine.process_action(request=_req("agent_a", "OPEN_LONG", _ts(1), qty=Decimal("1")))
    first_hash = first.ledger_entry.entry_hash
    first_dump = first.ledger_entry.model_dump(mode="json")
    second = engine.process_action(request=_req("agent_a", "HOLD", _ts(2)))
    assert len(engine.ledger) == 2
    assert engine.ledger[0].entry_hash == first_hash
    assert engine.ledger[0].model_dump(mode="json") == first_dump
    assert second.ledger_entry.previous_entry_hash == first_hash


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in demo trading account engine")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_demo_trading_account_engine_demo()
    assert payload["safety"]["no_network_calls"] is True


def _import_targets(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("agent_arena/demo_trading/account_engine.py"),
        Path("agent_arena/contracts/demo_trading_account_v1.py"),
        Path("scripts/run_demo_trading_account_engine_demo.py"),
    ]
    imports: list[str] = []
    for path in targets:
        imports.extend(_import_targets(path))
    assert not any("keeta" in name.lower() for name in imports)

    import agent_arena.demo_trading.account_engine as mod

    reloaded = importlib.reload(mod)
    assert hasattr(reloaded, "DemoTradingAccountEngine")


def test_no_live_trading_integration() -> None:
    targets = [
        Path("agent_arena/demo_trading/account_engine.py"),
        Path("scripts/run_demo_trading_account_engine_demo.py"),
    ]
    imports: list[str] = []
    for path in targets:
        imports.extend(_import_targets(path))
    forbidden = {"ccxt", "binance", "bybit", "kraken", "coinbase", "polymarket", "web3"}
    for name in imports:
        root = name.split(".")[0].lower()
        assert root not in forbidden


def test_artifacts_created() -> None:
    run_demo_trading_account_engine_demo()
    assert (ARTIFACT_DIR / "demo_trading_accounts.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_positions.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_orders.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_fills.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_ledger.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_account_snapshots.json").exists()
