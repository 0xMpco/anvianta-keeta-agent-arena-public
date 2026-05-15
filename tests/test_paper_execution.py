from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from agent_arena.paper.account import PaperAccountState
from agent_arena.paper.execution import PaperExecutionConfig, clamp_or_reject_exposure, execute_fill


def _account() -> PaperAccountState:
    return PaperAccountState.create(
        agent_id="agent_x",
        symbol="BTCUSDT",
        starting_equity=Decimal("10000"),
        max_exposure=0.5,
    )


def test_exposure_clamp_status() -> None:
    cfg = PaperExecutionConfig(max_exposure=0.5)
    status, clamped, _ = clamp_or_reject_exposure(0.9, cfg)
    assert status == "CLAMPED"
    assert clamped == 0.5


def test_long_then_close_realized_pnl_deterministic() -> None:
    cfg = PaperExecutionConfig(fee_bps=0.0, slippage_bps=0.0, starting_equity=Decimal("10000"), max_exposure=0.5)
    account = _account()
    t = datetime.now(UTC)
    execute_fill(
        account=account,
        action="LONG",
        target_exposure=0.5,
        symbol="BTCUSDT",
        context_id="ctx1",
        ts=t,
        reference_price=Decimal("100"),
        config=cfg,
    )
    out = execute_fill(
        account=account,
        action="CLOSE",
        target_exposure=0.0,
        symbol="BTCUSDT",
        context_id="ctx2",
        ts=t,
        reference_price=Decimal("110"),
        config=cfg,
    )
    assert out["realized_pnl_delta"] == Decimal("500")
    assert account.equity == Decimal("10500")

