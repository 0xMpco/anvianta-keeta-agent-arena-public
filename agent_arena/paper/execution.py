from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from agent_arena.paper.account import PaperAccountState


@dataclass(frozen=True)
class PaperExecutionConfig:
    fee_bps: float = 2.0
    slippage_bps: float = 1.0
    starting_equity: Decimal = Decimal("10000")
    max_exposure: float = 0.50
    clamp_exposure: bool = True


def _signed_exposure(side: Literal["LONG", "SHORT", "FLAT"], exposure: float) -> float:
    if side == "LONG":
        return abs(exposure)
    if side == "SHORT":
        return -abs(exposure)
    return 0.0


def _clamp_exposure(raw_exposure: float, max_exposure: float) -> tuple[float, bool]:
    clamped = max(-max_exposure, min(max_exposure, raw_exposure))
    return clamped, clamped != raw_exposure


def _apply_fee(notional: Decimal, fee_bps: float) -> Decimal:
    return notional * Decimal(str(fee_bps / 10000.0))


def _apply_slippage(price: Decimal, action: str, slippage_bps: float) -> Decimal:
    ratio = Decimal(str(slippage_bps / 10000.0))
    if action == "LONG":
        return price * (Decimal("1") + ratio)
    if action == "SHORT":
        return price * (Decimal("1") - ratio)
    if action == "CLOSE":
        return price
    return price


def _realized_for_close(account: PaperAccountState, close_price: Decimal) -> Decimal:
    position = account.current_position
    if position.side == "FLAT" or position.entry_price is None:
        return Decimal("0")
    direction = Decimal("1") if position.side == "LONG" else Decimal("-1")
    notional = account.starting_equity * Decimal(str(abs(position.exposure)))
    gross = notional * (((close_price / position.entry_price) - Decimal("1")) * direction)
    return gross


def execute_fill(
    *,
    account: PaperAccountState,
    action: str,
    target_exposure: float,
    symbol: str,
    context_id: str,
    ts: datetime,
    reference_price: Decimal,
    config: PaperExecutionConfig,
) -> dict[str, Any]:
    side: Literal["LONG", "SHORT", "FLAT"] = "FLAT"
    if action == "LONG":
        side = "LONG"
    elif action == "SHORT":
        side = "SHORT"

    fill_price = _apply_slippage(reference_price, action, config.slippage_bps)
    notional = account.starting_equity * Decimal(str(abs(target_exposure)))
    fee = _apply_fee(notional, config.fee_bps) if action in {"LONG", "SHORT"} else Decimal("0")
    close_fee = Decimal("0")
    realized_delta = Decimal("0")

    if action == "CLOSE":
        realized_delta = _realized_for_close(account, reference_price)
        close_notional = account.starting_equity * Decimal(str(abs(account.current_position.exposure)))
        close_fee = _apply_fee(close_notional, config.fee_bps) if close_notional > 0 else Decimal("0")
        account.realized_pnl += realized_delta - close_fee
        account.cash = account.starting_equity + account.realized_pnl
        account.current_position.side = "FLAT"
        account.current_position.exposure = 0.0
        account.current_position.entry_price = None
        account.current_position.entry_context_id = None
        account.current_position.entry_ts = None
        account.mark(mark_price=reference_price)
    else:
        if account.current_position.side != "FLAT":
            prior_realized = _realized_for_close(account, reference_price)
            prior_notional = account.starting_equity * Decimal(str(abs(account.current_position.exposure)))
            prior_fee = _apply_fee(prior_notional, config.fee_bps) if prior_notional > 0 else Decimal("0")
            account.realized_pnl += prior_realized - prior_fee
            close_fee += prior_fee
        account.current_position.side = side
        account.current_position.exposure = abs(target_exposure)
        account.current_position.entry_price = fill_price
        account.current_position.entry_context_id = context_id
        account.current_position.entry_ts = ts
        account.realized_pnl -= fee
        account.cash = account.starting_equity + account.realized_pnl
        account.mark(mark_price=reference_price)

    return {
        "fill_price": fill_price,
        "reference_price": reference_price,
        "fee_notional": fee + close_fee,
        "realized_pnl_delta": realized_delta,
        "post_side": account.current_position.side,
        "post_exposure": _signed_exposure(account.current_position.side, account.current_position.exposure),
        "post_equity": account.equity,
    }


def clamp_or_reject_exposure(raw_exposure: float, config: PaperExecutionConfig) -> tuple[str, float, str]:
    if raw_exposure < -1.0 or raw_exposure > 1.0:
        return "REJECTED_INVALID_EXPOSURE", 0.0, "target_exposure out of [-1,1]"
    clamped, changed = _clamp_exposure(raw_exposure, config.max_exposure)
    if changed and not config.clamp_exposure:
        return "REJECTED_MAX_EXPOSURE", 0.0, "target_exposure exceeds max_exposure"
    if changed:
        return "CLAMPED", clamped, "target_exposure clamped to max_exposure"
    return "OK", clamped, "accepted"

