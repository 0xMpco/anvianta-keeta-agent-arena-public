from __future__ import annotations

from decimal import Decimal

from agent_arena.paper.account import PaperAccountState


def test_account_initialization_and_mark() -> None:
    account = PaperAccountState.create(
        agent_id="agent_test",
        symbol="BTCUSDT",
        starting_equity=Decimal("10000"),
        max_exposure=0.5,
    )
    assert account.equity == Decimal("10000")
    account.mark(mark_price=Decimal("100"))
    assert account.unrealized_pnl == Decimal("0")
    assert account.max_drawdown == Decimal("0")

