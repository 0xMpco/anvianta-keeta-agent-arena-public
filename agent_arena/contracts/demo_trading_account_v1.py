from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DemoTradingActionType = Literal[
    "OPEN_LONG",
    "OPEN_SHORT",
    "INCREASE",
    "REDUCE",
    "CLOSE",
    "HOLD",
    "SET_STOP_LOSS",
    "SET_TAKE_PROFIT",
]


class DemoTradingRiskLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_risk_limits.v1"] = "agent_arena.demo_trading_risk_limits.v1"
    initial_balance: Decimal = Field(gt=Decimal("0"))
    fee_bps: float = Field(ge=0.0, le=1000.0)
    slippage_bps: float = Field(ge=0.0, le=1000.0)
    max_exposure_notional: Decimal = Field(gt=Decimal("0"))
    max_leverage: Decimal = Field(gt=Decimal("0"))
    max_drawdown_pct: float = Field(ge=0.0, le=1.0)
    allowed_markets: list[str] = Field(min_length=1)
    allow_negative_balance: bool = False


class DemoTradingAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_account.v1"] = "agent_arena.demo_trading_account.v1"
    account_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    risk_limits: DemoTradingRiskLimits
    balance: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    equity: Decimal
    peak_equity: Decimal
    drawdown_pct: float = Field(ge=0.0, le=1.0)
    exposure_notional: Decimal
    leverage: Decimal = Field(ge=Decimal("0"))
    risk_violations: int = Field(ge=0)
    status: Literal["ACTIVE", "RISK_LOCKED_MAX_DRAWDOWN"] = "ACTIVE"
    created_at: datetime
    updated_at: datetime


class DemoTradingPosition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_position.v1"] = "agent_arena.demo_trading_position.v1"
    position_id: str = Field(min_length=3, max_length=128)
    account_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    market: str = Field(min_length=3, max_length=64)
    side: Literal["LONG", "SHORT"]
    quantity: Decimal = Field(gt=Decimal("0"))
    entry_price: Decimal = Field(gt=Decimal("0"))
    mark_price: Decimal = Field(gt=Decimal("0"))
    stop_loss_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    take_profit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    unrealized_pnl: Decimal
    opened_at: datetime
    updated_at: datetime


class DemoTradingOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_order.v1"] = "agent_arena.demo_trading_order.v1"
    order_id: str = Field(min_length=3, max_length=128)
    account_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    market: str = Field(min_length=3, max_length=64)
    action: DemoTradingActionType
    requested_quantity: Decimal | None = Field(default=None, gt=Decimal("0"))
    stop_loss_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    take_profit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    reference_price: Decimal = Field(ge=Decimal("0"))
    status: Literal["FILLED", "REJECTED", "NO_FILL"]
    rejection_code: str | None = None
    rejection_reason: str | None = None
    submitted_at: datetime
    processed_at: datetime


class DemoTradingFill(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_fill.v1"] = "agent_arena.demo_trading_fill.v1"
    fill_id: str = Field(min_length=3, max_length=128)
    order_id: str = Field(min_length=3, max_length=128)
    account_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    market: str = Field(min_length=3, max_length=64)
    side: Literal["BUY", "SELL"]
    quantity: Decimal = Field(gt=Decimal("0"))
    reference_price: Decimal = Field(gt=Decimal("0"))
    fill_price: Decimal = Field(gt=Decimal("0"))
    slippage_amount: Decimal
    fee_paid: Decimal = Field(ge=Decimal("0"))
    realized_pnl_delta: Decimal
    filled_at: datetime


class DemoTradingAccountSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_account_snapshot.v1"] = "agent_arena.demo_trading_account_snapshot.v1"
    snapshot_id: str = Field(min_length=3, max_length=128)
    account_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    order_id: str = Field(min_length=3, max_length=128)
    market: str = Field(min_length=3, max_length=64)
    ts: datetime
    balance: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    equity: Decimal
    peak_equity: Decimal
    drawdown_pct: float = Field(ge=0.0, le=1.0)
    exposure_notional: Decimal
    leverage: Decimal = Field(ge=Decimal("0"))
    risk_violations: int = Field(ge=0)
    status: Literal["ACTIVE", "RISK_LOCKED_MAX_DRAWDOWN"]
    open_positions: list[DemoTradingPosition] = Field(default_factory=list)


class DemoTradingLedgerEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_ledger_entry.v1"] = "agent_arena.demo_trading_ledger_entry.v1"
    ledger_entry_id: str = Field(min_length=3, max_length=128)
    sequence_number: int = Field(ge=1)
    created_at: datetime
    account_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    order_id: str = Field(min_length=3, max_length=128)
    action: DemoTradingActionType
    entry_type: Literal["ORDER_FILLED", "ORDER_REJECTED", "ORDER_NO_FILL"]
    previous_entry_hash: str | None = Field(default=None, max_length=200)
    entry_hash: str = Field(min_length=8, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DemoTradingActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_action_request.v1"] = "agent_arena.demo_trading_action_request.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    market: str = Field(min_length=3, max_length=64)
    action: DemoTradingActionType
    quantity: Decimal | None = Field(default=None, gt=Decimal("0"))
    stop_loss_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    take_profit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    submitted_at: datetime

    @model_validator(mode="after")
    def validate_payload(self) -> DemoTradingActionRequest:
        if self.action in {"OPEN_LONG", "OPEN_SHORT", "INCREASE", "REDUCE"} and self.quantity is None:
            raise ValueError(f"quantity is required for action {self.action}")
        if self.action == "SET_STOP_LOSS" and self.stop_loss_price is None:
            raise ValueError("stop_loss_price is required for SET_STOP_LOSS")
        if self.action == "SET_TAKE_PROFIT" and self.take_profit_price is None:
            raise ValueError("take_profit_price is required for SET_TAKE_PROFIT")
        return self
