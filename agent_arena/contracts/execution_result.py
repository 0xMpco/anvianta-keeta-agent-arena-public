from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PaperOrderV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.paper_order.v1"] = "agent_arena.paper_order.v1"
    round_id: str
    order_id: str
    decision_hash: str
    decision_action: Literal["NO_TRADE", "LONG", "SHORT", "CLOSE"]
    agent_id: str
    symbol: str
    context_id: str
    submitted_at: datetime
    target_exposure: float
    clamped_exposure: float
    status: str
    status_reason: str


class PaperFillV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.paper_fill.v1"] = "agent_arena.paper_fill.v1"
    round_id: str
    fill_id: str
    order_id: str
    agent_id: str
    symbol: str
    side: Literal["LONG", "SHORT", "CLOSE"]
    filled_exposure: float
    reference_price: Decimal
    fill_price: Decimal
    fee_bps: float
    slippage_bps: float
    fee_notional: Decimal
    realized_pnl_delta: Decimal
    filled_at_context_id: str
    filled_at_ts: datetime


class AccountSnapshotV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.account_snapshot.v1"] = "agent_arena.account_snapshot.v1"
    round_id: str
    snapshot_id: str
    agent_id: str
    context_id: str
    ts: datetime
    cash: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    equity: Decimal
    max_drawdown: Decimal
    current_position_side: Literal["LONG", "SHORT", "FLAT"]
    current_position_exposure: float
    mark_price: Decimal | None = None


class PaperRoundResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.paper_round_result.v1"] = "agent_arena.paper_round_result.v1"
    round_id: str
    generated_at: datetime
    context_count: int
    decision_count: int
    order_count: int
    fill_count: int
    pending_count: int
    no_action_count: int
    rejected_count: int
    agents: list[dict]

