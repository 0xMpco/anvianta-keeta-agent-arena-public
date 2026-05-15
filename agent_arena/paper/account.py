from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


@dataclass
class PositionState:
    symbol: str
    side: Literal["LONG", "SHORT", "FLAT"] = "FLAT"
    exposure: float = 0.0
    entry_price: Decimal | None = None
    entry_context_id: str | None = None
    entry_ts: datetime | None = None
    mark_price: Decimal | None = None
    unrealized_pnl: Decimal = Decimal("0")


@dataclass
class PaperAccountState:
    agent_id: str
    starting_equity: Decimal
    cash: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    current_position: PositionState
    equity: Decimal
    max_exposure: float
    max_drawdown: Decimal
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    peak_equity: Decimal = field(default=Decimal("0"))

    @classmethod
    def create(cls, *, agent_id: str, symbol: str, starting_equity: Decimal, max_exposure: float) -> PaperAccountState:
        now = utc_now()
        return cls(
            agent_id=agent_id,
            starting_equity=starting_equity,
            cash=starting_equity,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            current_position=PositionState(symbol=symbol),
            equity=starting_equity,
            max_exposure=max_exposure,
            max_drawdown=Decimal("0"),
            created_at=now,
            updated_at=now,
            peak_equity=starting_equity,
        )

    def mark(self, *, mark_price: Decimal) -> None:
        self.current_position.mark_price = mark_price
        if self.current_position.side == "FLAT" or self.current_position.entry_price is None:
            self.current_position.unrealized_pnl = Decimal("0")
        else:
            direction = Decimal("1") if self.current_position.side == "LONG" else Decimal("-1")
            notional = self.starting_equity * Decimal(str(abs(self.current_position.exposure)))
            price_move = (mark_price / self.current_position.entry_price) - Decimal("1")
            self.current_position.unrealized_pnl = notional * price_move * direction
        self.unrealized_pnl = self.current_position.unrealized_pnl
        self.equity = self.cash + self.unrealized_pnl
        if self.equity > self.peak_equity:
            self.peak_equity = self.equity
        drawdown = self.peak_equity - self.equity
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown
        self.updated_at = utc_now()

