from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from agent_arena.contracts.demo_account_v1 import (
    DemoAccountActionV1,
    DemoAccountFillV1,
    DemoAccountRiskConfigV1,
    DemoAccountSnapshotV1,
    DemoAccountV1,
    DemoPositionV1,
)


def _d(value: Decimal | float | int | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _fee_amount(notional: Decimal, fee_bps: float) -> Decimal:
    return notional * _d(fee_bps) / _d(10000)


def _slipped_price(reference_price: Decimal, *, is_buy: bool, slippage_bps: float) -> Decimal:
    ratio = _d(slippage_bps) / _d(10000)
    if is_buy:
        return reference_price * (_d(1) + ratio)
    return reference_price * (_d(1) - ratio)


@dataclass(frozen=True)
class DemoActionOutcomeV1:
    fill: DemoAccountFillV1
    snapshot: DemoAccountSnapshotV1


class DemoAccountArenaV2Engine:
    """Deterministic per-agent demo account engine for Demo Account Arena v2."""

    def __init__(self, *, risk_config_by_agent: dict[str, DemoAccountRiskConfigV1]) -> None:
        self._accounts: dict[str, DemoAccountV1] = {}
        self._fill_counter = 0
        self._snapshot_counter = 0
        for agent_id in sorted(risk_config_by_agent.keys()):
            self._accounts[agent_id] = self._new_account(agent_id=agent_id, risk_config=risk_config_by_agent[agent_id])

    @property
    def accounts(self) -> dict[str, DemoAccountV1]:
        return self._accounts

    def process_action(self, *, action: DemoAccountActionV1, market_prices: dict[str, Decimal]) -> DemoActionOutcomeV1:
        account = self._accounts.get(action.agent_id)
        if account is None:
            return self._build_rejection_without_account(
                action=action,
                reference_price=market_prices.get(action.market, _d(0)),
                code="UNKNOWN_AGENT",
                reason="agent account not found",
            )

        reference_price = market_prices.get(action.market)
        if reference_price is None:
            return self._reject(
                account=account,
                action=action,
                reference_price=_d(0),
                code="MISSING_MARKET_PRICE",
                reason="missing market price for action market",
            )

        self._refresh_account_state(account=account, market_prices=market_prices, as_of=action.submitted_at)

        guard = self._validate_guardrails(account=account, action=action)
        if guard is not None:
            return self._reject(account=account, action=action, reference_price=reference_price, code=guard[0], reason=guard[1])

        if action.action == "HOLD":
            account.activity_count += 1
            account.updated_at = action.submitted_at
            fill = self._make_fill(
                account=account,
                action=action,
                reference_price=reference_price,
                fill_price=reference_price,
                status="NO_OP",
            )
            snapshot = self._make_snapshot(account=account, action=action)
            return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

        position = account.positions.get(action.market)
        requested_quantity = _d(action.quantity or 0)

        if action.action in {"OPEN_LONG", "OPEN_SHORT"}:
            if position is not None:
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="POSITION_ALREADY_EXISTS",
                    reason="position already exists; use INCREASE/REDUCE/CLOSE",
                )
            new_side = "LONG" if action.action == "OPEN_LONG" else "SHORT"
            is_buy = action.action == "OPEN_LONG"
            fill_price = _slipped_price(reference_price, is_buy=is_buy, slippage_bps=account.risk_config.slippage_bps)
            fee = _fee_amount(fill_price * requested_quantity, account.risk_config.fee_bps)
            cash_after = account.cash_balance - fee
            if not account.risk_config.allow_negative_cash and cash_after < _d(0):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="INSUFFICIENT_CASH_FOR_FEES",
                    reason="fee debit would make cash negative",
                )
            projected = DemoPositionV1(
                market=action.market,
                side=new_side,
                quantity=requested_quantity,
                entry_price=fill_price,
                mark_price=reference_price,
                unrealized_pnl=_d(0),
                stop_loss_price=None,
                take_profit_price=None,
                opened_at=action.submitted_at,
                updated_at=action.submitted_at,
            )
            if self._projected_exposure_exceeds(account=account, market=action.market, projected_position=projected, market_prices=market_prices):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="MAX_EXPOSURE_EXCEEDED",
                    reason="projected exposure exceeds configured maximum",
                )
            account.cash_balance = cash_after
            account.positions[action.market] = projected
            account.activity_count += 1
            account.updated_at = action.submitted_at
            self._refresh_account_state(account=account, market_prices=market_prices, as_of=action.submitted_at)
            fill = self._make_fill(
                account=account,
                action=action,
                reference_price=reference_price,
                fill_price=fill_price,
                status="FILLED",
                requested_quantity=requested_quantity,
                filled_quantity=requested_quantity,
                fee_paid=fee,
            )
            snapshot = self._make_snapshot(account=account, action=action)
            return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

        if action.action == "INCREASE":
            if position is None:
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot increase: position does not exist",
                )
            is_buy = position.side == "LONG"
            fill_price = _slipped_price(reference_price, is_buy=is_buy, slippage_bps=account.risk_config.slippage_bps)
            fee = _fee_amount(fill_price * requested_quantity, account.risk_config.fee_bps)
            cash_after = account.cash_balance - fee
            if not account.risk_config.allow_negative_cash and cash_after < _d(0):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="INSUFFICIENT_CASH_FOR_FEES",
                    reason="fee debit would make cash negative",
                )
            old_qty = position.quantity
            new_qty = old_qty + requested_quantity
            new_entry = ((position.entry_price * old_qty) + (fill_price * requested_quantity)) / new_qty
            projected = DemoPositionV1(
                market=position.market,
                side=position.side,
                quantity=new_qty,
                entry_price=new_entry,
                mark_price=reference_price,
                unrealized_pnl=_d(0),
                stop_loss_price=position.stop_loss_price,
                take_profit_price=position.take_profit_price,
                opened_at=position.opened_at,
                updated_at=action.submitted_at,
            )
            if self._projected_exposure_exceeds(account=account, market=action.market, projected_position=projected, market_prices=market_prices):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="MAX_EXPOSURE_EXCEEDED",
                    reason="position increase exceeds max exposure",
                )
            account.cash_balance = cash_after
            account.positions[action.market] = projected
            account.activity_count += 1
            account.updated_at = action.submitted_at
            self._refresh_account_state(account=account, market_prices=market_prices, as_of=action.submitted_at)
            fill = self._make_fill(
                account=account,
                action=action,
                reference_price=reference_price,
                fill_price=fill_price,
                status="FILLED",
                requested_quantity=requested_quantity,
                filled_quantity=requested_quantity,
                fee_paid=fee,
            )
            snapshot = self._make_snapshot(account=account, action=action)
            return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

        if action.action in {"REDUCE", "CLOSE"}:
            if position is None:
                code = "NO_POSITION_TO_CLOSE" if action.action == "CLOSE" else "NO_POSITION_TO_REDUCE"
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code=code,
                    reason="position does not exist",
                )
            reduce_qty = position.quantity if action.action == "CLOSE" else requested_quantity
            if reduce_qty > position.quantity:
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="REDUCE_EXCEEDS_POSITION",
                    reason="reduce quantity exceeds open position quantity",
                )
            is_buy = position.side == "SHORT"
            fill_price = _slipped_price(reference_price, is_buy=is_buy, slippage_bps=account.risk_config.slippage_bps)
            fee = _fee_amount(fill_price * reduce_qty, account.risk_config.fee_bps)
            if position.side == "LONG":
                realized_delta = (fill_price - position.entry_price) * reduce_qty
            else:
                realized_delta = (position.entry_price - fill_price) * reduce_qty
            cash_after = account.cash_balance + realized_delta - fee
            if not account.risk_config.allow_negative_cash and cash_after < _d(0):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="INSUFFICIENT_CASH_AFTER_REALIZATION",
                    reason="action would result in negative cash",
                )
            remaining = position.quantity - reduce_qty
            account.realized_pnl += realized_delta
            account.cash_balance = cash_after
            if remaining == _d(0):
                del account.positions[action.market]
            else:
                account.positions[action.market] = DemoPositionV1(
                    market=position.market,
                    side=position.side,
                    quantity=remaining,
                    entry_price=position.entry_price,
                    mark_price=reference_price,
                    unrealized_pnl=_d(0),
                    stop_loss_price=position.stop_loss_price,
                    take_profit_price=position.take_profit_price,
                    opened_at=position.opened_at,
                    updated_at=action.submitted_at,
                )
            account.activity_count += 1
            account.updated_at = action.submitted_at
            self._refresh_account_state(account=account, market_prices=market_prices, as_of=action.submitted_at)
            fill = self._make_fill(
                account=account,
                action=action,
                reference_price=reference_price,
                fill_price=fill_price,
                status="FILLED",
                requested_quantity=reduce_qty,
                filled_quantity=reduce_qty,
                fee_paid=fee,
                realized_pnl_delta=realized_delta,
            )
            snapshot = self._make_snapshot(account=account, action=action)
            return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

        if action.action == "SET_STOP_LOSS":
            if position is None:
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot set stop loss without an open position",
                )
            if not self._valid_stop_loss_for_side(position.side, action.stop_loss_price or _d(0), position.entry_price):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="INVALID_STOP_LOSS",
                    reason="stop loss must be below long entry or above short entry",
                )
            position.stop_loss_price = action.stop_loss_price
            position.updated_at = action.submitted_at
            account.activity_count += 1
            account.updated_at = action.submitted_at
            self._refresh_account_state(account=account, market_prices=market_prices, as_of=action.submitted_at)
            fill = self._make_fill(
                account=account,
                action=action,
                reference_price=reference_price,
                fill_price=reference_price,
                status="NO_OP",
            )
            snapshot = self._make_snapshot(account=account, action=action)
            return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

        if action.action == "SET_TAKE_PROFIT":
            if position is None:
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot set take profit without an open position",
                )
            if not self._valid_take_profit_for_side(position.side, action.take_profit_price or _d(0), position.entry_price):
                return self._reject(
                    account=account,
                    action=action,
                    reference_price=reference_price,
                    code="INVALID_TAKE_PROFIT",
                    reason="take profit must be above long entry or below short entry",
                )
            position.take_profit_price = action.take_profit_price
            position.updated_at = action.submitted_at
            account.activity_count += 1
            account.updated_at = action.submitted_at
            self._refresh_account_state(account=account, market_prices=market_prices, as_of=action.submitted_at)
            fill = self._make_fill(
                account=account,
                action=action,
                reference_price=reference_price,
                fill_price=reference_price,
                status="NO_OP",
            )
            snapshot = self._make_snapshot(account=account, action=action)
            return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

        return self._reject(
            account=account,
            action=action,
            reference_price=reference_price,
            code="UNSUPPORTED_ACTION",
            reason="unsupported action",
        )

    def score_accounts(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for agent_id in sorted(self._accounts.keys()):
            account = self._accounts[agent_id]
            initial = account.risk_config.initial_balance
            pnl_total = account.equity - initial
            activity_score = min(account.activity_count / 10.0, 1.0)
            drawdown_penalty = initial * _d(account.max_drawdown_pct_seen)
            violation_penalty = _d(account.risk_violations) * _d(25)
            risk_adjusted = pnl_total - drawdown_penalty - violation_penalty + _d(activity_score) * _d(10)
            rows.append(
                {
                    "agent_id": agent_id,
                    "account_id": account.account_id,
                    "final_equity": str(account.equity),
                    "realized_pnl": str(account.realized_pnl),
                    "unrealized_pnl": str(account.unrealized_pnl),
                    "max_drawdown_pct": account.max_drawdown_pct_seen,
                    "risk_violations": account.risk_violations,
                    "activity_score": activity_score,
                    "risk_adjusted_score": str(risk_adjusted),
                }
            )
        return rows

    def _new_account(self, *, agent_id: str, risk_config: DemoAccountRiskConfigV1) -> DemoAccountV1:
        now = risk_config.episode_start
        start = risk_config.initial_balance
        return DemoAccountV1(
            account_id=f"demo_{agent_id}",
            agent_id=agent_id,
            risk_config=risk_config,
            cash_balance=start,
            realized_pnl=_d(0),
            unrealized_pnl=_d(0),
            equity=start,
            peak_equity=start,
            max_drawdown_pct_seen=0.0,
            exposure_notional=_d(0),
            risk_violations=0,
            activity_count=0,
            status="ACTIVE",
            positions={},
            created_at=now,
            updated_at=now,
        )

    def _validate_guardrails(self, *, account: DemoAccountV1, action: DemoAccountActionV1) -> tuple[str, str] | None:
        cfg = account.risk_config
        if action.market not in cfg.allowed_markets:
            return ("UNSUPPORTED_MARKET", "market is not in allowed_markets")
        if action.submitted_at < cfg.episode_start or action.submitted_at > cfg.episode_end:
            return ("OUTSIDE_EPISODE_WINDOW", "action is outside configured episode window")
        if account.activity_count >= cfg.max_actions_per_episode:
            return ("MAX_ACTIONS_EXCEEDED", "max_actions_per_episode reached")
        if account.status == "RISK_LOCKED_MAX_DRAWDOWN" and action.action in {"OPEN_LONG", "OPEN_SHORT", "INCREASE"}:
            return ("MAX_DRAWDOWN_LOCK", "account is locked by max drawdown")
        return None

    def _refresh_account_state(self, *, account: DemoAccountV1, market_prices: dict[str, Decimal], as_of) -> None:
        total_unrealized = _d(0)
        total_exposure = _d(0)
        for market, position in account.positions.items():
            mark = market_prices.get(market, position.mark_price)
            position.mark_price = mark
            if position.side == "LONG":
                position.unrealized_pnl = (mark - position.entry_price) * position.quantity
            else:
                position.unrealized_pnl = (position.entry_price - mark) * position.quantity
            position.updated_at = as_of
            total_unrealized += position.unrealized_pnl
            total_exposure += abs(mark * position.quantity)

        account.unrealized_pnl = total_unrealized
        account.exposure_notional = total_exposure
        account.equity = account.cash_balance + account.unrealized_pnl
        if account.equity > account.peak_equity:
            account.peak_equity = account.equity
        if account.peak_equity > _d(0):
            drawdown_pct = float((account.peak_equity - account.equity) / account.peak_equity)
            if drawdown_pct > account.max_drawdown_pct_seen:
                account.max_drawdown_pct_seen = drawdown_pct
        if account.max_drawdown_pct_seen > account.risk_config.max_drawdown_pct:
            account.status = "RISK_LOCKED_MAX_DRAWDOWN"
        account.updated_at = as_of

    def _projected_exposure_exceeds(
        self,
        *,
        account: DemoAccountV1,
        market: str,
        projected_position: DemoPositionV1 | None,
        market_prices: dict[str, Decimal],
    ) -> bool:
        total = _d(0)
        for mkt, pos in account.positions.items():
            if mkt == market:
                continue
            mark = market_prices.get(mkt, pos.mark_price)
            total += abs(mark * pos.quantity)
        if projected_position is not None:
            projected_mark = market_prices.get(market, projected_position.mark_price)
            total += abs(projected_mark * projected_position.quantity)
        return total > account.risk_config.max_exposure_notional

    def _reject(
        self,
        *,
        account: DemoAccountV1,
        action: DemoAccountActionV1,
        reference_price: Decimal,
        code: str,
        reason: str,
    ) -> DemoActionOutcomeV1:
        account.risk_violations += 1
        account.updated_at = action.submitted_at
        fill = self._make_fill(
            account=account,
            action=action,
            reference_price=reference_price,
            fill_price=reference_price,
            status="REJECTED",
            requested_quantity=_d(action.quantity or 0),
            rejection_code=code,
            rejection_reason=reason,
        )
        snapshot = self._make_snapshot(account=account, action=action)
        return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

    def _build_rejection_without_account(
        self,
        *,
        action: DemoAccountActionV1,
        reference_price: Decimal,
        code: str,
        reason: str,
    ) -> DemoActionOutcomeV1:
        self._fill_counter += 1
        self._snapshot_counter += 1
        fill = DemoAccountFillV1(
            fill_id=f"demo_fill_{self._fill_counter:06d}",
            account_id="unknown",
            agent_id=action.agent_id,
            action_id=action.action_id,
            market=action.market,
            action=action.action,
            status="REJECTED",
            rejection_code=code,
            rejection_reason=reason,
            reference_price=reference_price,
            fill_price=reference_price,
            requested_quantity=_d(action.quantity or 0),
            filled_quantity=_d(0),
            fee_paid=_d(0),
            realized_pnl_delta=_d(0),
            cash_after=_d(0),
            equity_after=_d(0),
            exposure_after=_d(0),
            created_at=action.submitted_at,
        )
        snapshot = DemoAccountSnapshotV1(
            snapshot_id=f"demo_snap_{self._snapshot_counter:06d}",
            account_id="unknown",
            agent_id=action.agent_id,
            action_id=action.action_id,
            market=action.market,
            ts=action.submitted_at,
            cash_balance=_d(0),
            realized_pnl=_d(0),
            unrealized_pnl=_d(0),
            equity=_d(0),
            peak_equity=_d(0),
            max_drawdown_pct_seen=0.0,
            exposure_notional=_d(0),
            risk_violations=1,
            activity_count=0,
            status="ACTIVE",
            positions=[],
        )
        return DemoActionOutcomeV1(fill=fill, snapshot=snapshot)

    def _make_fill(
        self,
        *,
        account: DemoAccountV1,
        action: DemoAccountActionV1,
        reference_price: Decimal,
        fill_price: Decimal,
        status: str,
        requested_quantity: Decimal = Decimal("0"),
        filled_quantity: Decimal = Decimal("0"),
        fee_paid: Decimal = Decimal("0"),
        realized_pnl_delta: Decimal = Decimal("0"),
        rejection_code: str | None = None,
        rejection_reason: str | None = None,
    ) -> DemoAccountFillV1:
        self._fill_counter += 1
        return DemoAccountFillV1(
            fill_id=f"demo_fill_{self._fill_counter:06d}",
            account_id=account.account_id,
            agent_id=account.agent_id,
            action_id=action.action_id,
            market=action.market,
            action=action.action,
            status=status,  # type: ignore[arg-type]
            rejection_code=rejection_code,
            rejection_reason=rejection_reason,
            reference_price=reference_price,
            fill_price=fill_price,
            requested_quantity=requested_quantity,
            filled_quantity=filled_quantity,
            fee_paid=fee_paid,
            realized_pnl_delta=realized_pnl_delta,
            cash_after=account.cash_balance,
            equity_after=account.equity,
            exposure_after=account.exposure_notional,
            created_at=action.submitted_at,
        )

    def _make_snapshot(self, *, account: DemoAccountV1, action: DemoAccountActionV1) -> DemoAccountSnapshotV1:
        self._snapshot_counter += 1
        positions = [account.positions[mkt] for mkt in sorted(account.positions.keys())]
        return DemoAccountSnapshotV1(
            snapshot_id=f"demo_snap_{self._snapshot_counter:06d}",
            account_id=account.account_id,
            agent_id=account.agent_id,
            action_id=action.action_id,
            market=action.market,
            ts=action.submitted_at,
            cash_balance=account.cash_balance,
            realized_pnl=account.realized_pnl,
            unrealized_pnl=account.unrealized_pnl,
            equity=account.equity,
            peak_equity=account.peak_equity,
            max_drawdown_pct_seen=account.max_drawdown_pct_seen,
            exposure_notional=account.exposure_notional,
            risk_violations=account.risk_violations,
            activity_count=account.activity_count,
            status=account.status,
            positions=positions,
        )

    def _valid_stop_loss_for_side(self, side: str, stop: Decimal, entry: Decimal) -> bool:
        if side == "LONG":
            return stop < entry
        return stop > entry

    def _valid_take_profit_for_side(self, side: str, take: Decimal, entry: Decimal) -> bool:
        if side == "LONG":
            return take > entry
        return take < entry
