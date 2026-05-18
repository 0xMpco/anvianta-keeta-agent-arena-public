from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DemoAccountActionType = Literal[
    "OPEN_LONG",
    "OPEN_SHORT",
    "INCREASE",
    "REDUCE",
    "CLOSE",
    "HOLD",
    "SET_STOP_LOSS",
    "SET_TAKE_PROFIT",
]


class DemoPositionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_position.v1"] = "agent_arena.demo_position.v1"
    market: str = Field(min_length=3, max_length=64)
    side: Literal["LONG", "SHORT"]
    quantity: Decimal = Field(gt=Decimal("0"))
    entry_price: Decimal = Field(gt=Decimal("0"))
    mark_price: Decimal = Field(gt=Decimal("0"))
    unrealized_pnl: Decimal
    stop_loss_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    take_profit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    opened_at: datetime
    updated_at: datetime


class DemoAccountRiskConfigV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_risk_config.v1"] = "agent_arena.demo_account_risk_config.v1"
    initial_balance: Decimal = Field(gt=Decimal("0"))
    fee_bps: float = Field(ge=0.0, le=1000.0)
    slippage_bps: float = Field(ge=0.0, le=1000.0)
    max_exposure_notional: Decimal = Field(gt=Decimal("0"))
    max_drawdown_pct: float = Field(ge=0.0, le=1.0)
    allowed_markets: list[str] = Field(min_length=1)
    episode_start: datetime
    episode_end: datetime
    allow_negative_cash: bool = False
    max_actions_per_episode: int = Field(default=1000, ge=1)

    @model_validator(mode="after")
    def validate_episode_window(self) -> DemoAccountRiskConfigV1:
        if self.episode_end < self.episode_start:
            raise ValueError("episode_end must be >= episode_start")
        return self


class DemoAccountV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account.v1"] = "agent_arena.demo_account.v1"
    account_id: str = Field(min_length=6, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    risk_config: DemoAccountRiskConfigV1
    cash_balance: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    equity: Decimal
    peak_equity: Decimal
    max_drawdown_pct_seen: float = Field(ge=0.0, le=1.0)
    exposure_notional: Decimal
    risk_violations: int = Field(ge=0)
    activity_count: int = Field(ge=0)
    status: Literal["ACTIVE", "RISK_LOCKED_MAX_DRAWDOWN"] = "ACTIVE"
    positions: dict[str, DemoPositionV1] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class DemoAccountActionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_action.v1"] = "agent_arena.demo_account_action.v1"
    action_id: str = Field(min_length=6, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    market: str = Field(min_length=3, max_length=64)
    action: DemoAccountActionType
    quantity: Decimal | None = Field(default=None, gt=Decimal("0"))
    stop_loss_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    take_profit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    submitted_at: datetime

    @model_validator(mode="after")
    def validate_action_payload(self) -> DemoAccountActionV1:
        needs_qty = self.action in {"OPEN_LONG", "OPEN_SHORT", "INCREASE", "REDUCE"}
        if needs_qty and self.quantity is None:
            raise ValueError(f"quantity is required for action {self.action}")
        if self.action == "SET_STOP_LOSS" and self.stop_loss_price is None:
            raise ValueError("stop_loss_price is required for SET_STOP_LOSS")
        if self.action == "SET_TAKE_PROFIT" and self.take_profit_price is None:
            raise ValueError("take_profit_price is required for SET_TAKE_PROFIT")
        return self


class DemoAccountFillV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_fill.v1"] = "agent_arena.demo_account_fill.v1"
    fill_id: str
    account_id: str
    agent_id: str
    action_id: str
    market: str
    action: DemoAccountActionType
    status: Literal["FILLED", "REJECTED", "NO_OP"]
    rejection_code: str | None = None
    rejection_reason: str | None = None
    reference_price: Decimal
    fill_price: Decimal
    requested_quantity: Decimal = Decimal("0")
    filled_quantity: Decimal = Decimal("0")
    fee_paid: Decimal = Decimal("0")
    realized_pnl_delta: Decimal = Decimal("0")
    cash_after: Decimal
    equity_after: Decimal
    exposure_after: Decimal
    created_at: datetime


class DemoAccountSnapshotV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_snapshot.v1"] = "agent_arena.demo_account_snapshot.v1"
    snapshot_id: str
    account_id: str
    agent_id: str
    action_id: str
    market: str
    ts: datetime
    cash_balance: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    equity: Decimal
    peak_equity: Decimal
    max_drawdown_pct_seen: float = Field(ge=0.0, le=1.0)
    exposure_notional: Decimal
    risk_violations: int = Field(ge=0)
    activity_count: int = Field(ge=0)
    status: Literal["ACTIVE", "RISK_LOCKED_MAX_DRAWDOWN"]
    positions: list[DemoPositionV1] = Field(default_factory=list)
