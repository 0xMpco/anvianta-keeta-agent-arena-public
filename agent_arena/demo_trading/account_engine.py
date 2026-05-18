from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from agent_arena.contracts.demo_trading_account_v1 import (
    DemoTradingAccount,
    DemoTradingAccountSnapshot,
    DemoTradingActionRequest,
    DemoTradingFill,
    DemoTradingLedgerEntry,
    DemoTradingOrder,
    DemoTradingPosition,
    DemoTradingRiskLimits,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


def _d(value: Decimal | int | float | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


_Q = Decimal("0.00000001")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_Q, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class DemoTradingOutcome:
    order: DemoTradingOrder
    fill: DemoTradingFill | None
    snapshot: DemoTradingAccountSnapshot
    ledger_entry: DemoTradingLedgerEntry


class DemoTradingAccountEngine:
    """Local deterministic demo trading account engine with isolated per-agent state."""

    def __init__(
        self,
        *,
        risk_limits_by_agent: dict[str, DemoTradingRiskLimits],
        price_fixtures: dict[str, dict[datetime, Decimal]],
    ) -> None:
        self._accounts: dict[str, DemoTradingAccount] = {}
        self._positions_by_account_market: dict[str, DemoTradingPosition] = {}
        self._orders: list[DemoTradingOrder] = []
        self._fills: list[DemoTradingFill] = []
        self._ledger: list[DemoTradingLedgerEntry] = []
        self._snapshots: list[DemoTradingAccountSnapshot] = []

        self._order_counter = 0
        self._fill_counter = 0
        self._snapshot_counter = 0
        self._ledger_counter = 0

        self._price_fixtures = {
            market: {ts: _q(_d(price)) for ts, price in by_ts.items()}
            for market, by_ts in price_fixtures.items()
        }

        for agent_id in sorted(risk_limits_by_agent.keys()):
            limits = risk_limits_by_agent[agent_id]
            now = min(self._all_fixture_timestamps()) if self._all_fixture_timestamps() else datetime(2026, 1, 1)
            start = _q(limits.initial_balance)
            self._accounts[agent_id] = DemoTradingAccount(
                account_id=f"demo_trading_{agent_id}",
                agent_id=agent_id,
                risk_limits=limits,
                balance=start,
                realized_pnl=_d(0),
                unrealized_pnl=_d(0),
                equity=start,
                peak_equity=start,
                drawdown_pct=0.0,
                exposure_notional=_d(0),
                leverage=_d(0),
                risk_violations=0,
                status="ACTIVE",
                created_at=now,
                updated_at=now,
            )

    @property
    def accounts(self) -> dict[str, DemoTradingAccount]:
        return self._accounts

    @property
    def orders(self) -> list[DemoTradingOrder]:
        return list(self._orders)

    @property
    def fills(self) -> list[DemoTradingFill]:
        return list(self._fills)

    @property
    def ledger(self) -> list[DemoTradingLedgerEntry]:
        return list(self._ledger)

    @property
    def snapshots(self) -> list[DemoTradingAccountSnapshot]:
        return list(self._snapshots)

    def process_action(self, *, request: DemoTradingActionRequest) -> DemoTradingOutcome:
        account = self._accounts.get(request.agent_id)
        reference_price = self._lookup_price(request.market, request.submitted_at)
        if account is None:
            return self._reject_without_account(request=request, reference_price=reference_price, code="UNKNOWN_AGENT", reason="agent account not found")

        self._refresh_account(account=account, as_of=request.submitted_at)

        guard = self._validate_guardrails(account=account, request=request)
        if guard is not None:
            return self._reject(account=account, request=request, reference_price=reference_price, code=guard[0], reason=guard[1])

        key = self._position_key(account.account_id, request.market)
        position = self._positions_by_account_market.get(key)

        if request.action == "HOLD":
            order = self._build_order(account=account, request=request, reference_price=reference_price, status="NO_FILL")
            return self._finalize_no_fill(account=account, order=order, request=request, entry_type="ORDER_NO_FILL")

        if request.action == "SET_STOP_LOSS":
            if position is None:
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot set stop loss without a position",
                )
            position.stop_loss_price = request.stop_loss_price
            position.updated_at = request.submitted_at
            order = self._build_order(account=account, request=request, reference_price=reference_price, status="NO_FILL")
            return self._finalize_no_fill(account=account, order=order, request=request, entry_type="ORDER_NO_FILL")

        if request.action == "SET_TAKE_PROFIT":
            if position is None:
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot set take profit without a position",
                )
            position.take_profit_price = request.take_profit_price
            position.updated_at = request.submitted_at
            order = self._build_order(account=account, request=request, reference_price=reference_price, status="NO_FILL")
            return self._finalize_no_fill(account=account, order=order, request=request, entry_type="ORDER_NO_FILL")

        if request.action in {"OPEN_LONG", "OPEN_SHORT"}:
            if position is not None:
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="POSITION_ALREADY_OPEN",
                    reason="position exists; use INCREASE/REDUCE/CLOSE",
                )
            qty = _q(_d(request.quantity or 0))
            side = "LONG" if request.action == "OPEN_LONG" else "SHORT"
            trade_side = "BUY" if side == "LONG" else "SELL"
            fill_price = _q(self._apply_slippage(reference_price, trade_side, account.risk_limits.slippage_bps))
            fee = _q(self._fee(fill_price * qty, account.risk_limits.fee_bps))
            cash_after = _q(account.balance - fee)
            projected = DemoTradingPosition(
                position_id=f"{account.account_id}:{request.market}",
                account_id=account.account_id,
                agent_id=account.agent_id,
                market=request.market,
                side=side,  # type: ignore[arg-type]
                quantity=qty,
                entry_price=fill_price,
                mark_price=reference_price,
                stop_loss_price=None,
                take_profit_price=None,
                unrealized_pnl=_d(0),
                opened_at=request.submitted_at,
                updated_at=request.submitted_at,
            )
            gate = self._risk_gate_for_projected(account=account, projected_by_key={key: projected}, projected_balance=cash_after, as_of=request.submitted_at)
            if gate is not None:
                return self._reject(account=account, request=request, reference_price=reference_price, code=gate[0], reason=gate[1])
            account.balance = cash_after
            self._positions_by_account_market[key] = projected
            order = self._build_order(account=account, request=request, reference_price=reference_price, status="FILLED")
            fill = self._build_fill(
                order=order,
                account=account,
                quantity=qty,
                trade_side=trade_side,
                reference_price=reference_price,
                fill_price=fill_price,
                fee_paid=fee,
                realized_pnl_delta=_d(0),
                filled_at=request.submitted_at,
            )
            return self._finalize_fill(account=account, order=order, fill=fill, request=request)

        if request.action == "INCREASE":
            if position is None:
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot increase missing position",
                )
            qty = _q(_d(request.quantity or 0))
            trade_side = "BUY" if position.side == "LONG" else "SELL"
            fill_price = _q(self._apply_slippage(reference_price, trade_side, account.risk_limits.slippage_bps))
            fee = _q(self._fee(fill_price * qty, account.risk_limits.fee_bps))
            cash_after = _q(account.balance - fee)
            new_qty = _q(position.quantity + qty)
            new_entry = _q(((position.entry_price * position.quantity) + (fill_price * qty)) / new_qty)
            projected = position.model_copy(
                update={
                    "quantity": new_qty,
                    "entry_price": new_entry,
                    "mark_price": reference_price,
                    "updated_at": request.submitted_at,
                }
            )
            gate = self._risk_gate_for_projected(account=account, projected_by_key={key: projected}, projected_balance=cash_after, as_of=request.submitted_at)
            if gate is not None:
                return self._reject(account=account, request=request, reference_price=reference_price, code=gate[0], reason=gate[1])
            account.balance = cash_after
            self._positions_by_account_market[key] = projected
            order = self._build_order(account=account, request=request, reference_price=reference_price, status="FILLED")
            fill = self._build_fill(
                order=order,
                account=account,
                quantity=qty,
                trade_side=trade_side,
                reference_price=reference_price,
                fill_price=fill_price,
                fee_paid=fee,
                realized_pnl_delta=_d(0),
                filled_at=request.submitted_at,
            )
            return self._finalize_fill(account=account, order=order, fill=fill, request=request)

        if request.action in {"REDUCE", "CLOSE"}:
            if position is None:
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="NO_POSITION",
                    reason="cannot close/reduce missing position",
                )
            reduce_qty = position.quantity if request.action == "CLOSE" else _q(_d(request.quantity or 0))
            if reduce_qty > position.quantity:
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="REDUCE_TOO_LARGE",
                    reason="reduce quantity exceeds current quantity",
                )
            trade_side = "SELL" if position.side == "LONG" else "BUY"
            fill_price = _q(self._apply_slippage(reference_price, trade_side, account.risk_limits.slippage_bps))
            fee = _q(self._fee(fill_price * reduce_qty, account.risk_limits.fee_bps))
            realized = self._realized_delta(position=position, fill_price=fill_price, quantity=reduce_qty)
            cash_after = _q(account.balance + realized - fee)
            if (not account.risk_limits.allow_negative_balance) and cash_after < _d(0):
                return self._reject(
                    account=account,
                    request=request,
                    reference_price=reference_price,
                    code="NEGATIVE_BALANCE_BLOCKED",
                    reason="balance cannot go negative",
                )
            account.balance = cash_after
            account.realized_pnl = _q(account.realized_pnl + realized - fee)
            remaining = _q(position.quantity - reduce_qty)
            if remaining == _d(0):
                self._positions_by_account_market.pop(key, None)
            else:
                self._positions_by_account_market[key] = position.model_copy(
                    update={
                        "quantity": remaining,
                        "mark_price": reference_price,
                        "updated_at": request.submitted_at,
                    }
                )
            order = self._build_order(account=account, request=request, reference_price=reference_price, status="FILLED")
            fill = self._build_fill(
                order=order,
                account=account,
                quantity=reduce_qty,
                trade_side=trade_side,
                reference_price=reference_price,
                fill_price=fill_price,
                fee_paid=fee,
                realized_pnl_delta=realized,
                filled_at=request.submitted_at,
            )
            return self._finalize_fill(account=account, order=order, fill=fill, request=request)

        return self._reject(
            account=account,
            request=request,
            reference_price=reference_price,
            code="UNSUPPORTED_ACTION",
            reason="action is unsupported by the engine",
        )

    def export_artifacts(self, *, output_dir: Path) -> dict[str, str]:
        output_dir.mkdir(parents=True, exist_ok=True)
        paths = {
            "accounts": output_dir / "demo_trading_accounts.json",
            "positions": output_dir / "demo_trading_positions.json",
            "orders": output_dir / "demo_trading_orders.json",
            "fills": output_dir / "demo_trading_fills.json",
            "ledger": output_dir / "demo_trading_ledger.json",
            "snapshots": output_dir / "demo_trading_account_snapshots.json",
        }

        self._write_json(paths["accounts"], [self._accounts[k].model_dump(mode="json") for k in sorted(self._accounts.keys())])

        positions = [self._positions_by_account_market[k].model_dump(mode="json") for k in sorted(self._positions_by_account_market.keys())]
        self._write_json(paths["positions"], positions)
        self._write_json(paths["orders"], [row.model_dump(mode="json") for row in self._orders])
        self._write_json(paths["fills"], [row.model_dump(mode="json") for row in self._fills])
        self._write_json(paths["ledger"], [row.model_dump(mode="json") for row in self._ledger])
        self._write_json(paths["snapshots"], [row.model_dump(mode="json") for row in self._snapshots])
        return {name: str(path) for name, path in paths.items()}

    def _validate_guardrails(self, *, account: DemoTradingAccount, request: DemoTradingActionRequest) -> tuple[str, str] | None:
        if request.market not in account.risk_limits.allowed_markets:
            return ("MARKET_NOT_ALLOWED", "market not configured in risk limits")
        if self._lookup_price(request.market, request.submitted_at) == _d(0):
            return ("MISSING_PRICE_FIXTURE", "price fixture missing for action timestamp")
        if account.status == "RISK_LOCKED_MAX_DRAWDOWN" and request.action in {"OPEN_LONG", "OPEN_SHORT", "INCREASE"}:
            return ("MAX_DRAWDOWN_LOCKED", "account is locked due to max drawdown")
        return None

    def _risk_gate_for_projected(
        self,
        *,
        account: DemoTradingAccount,
        projected_by_key: dict[str, DemoTradingPosition],
        projected_balance: Decimal,
        as_of: datetime,
    ) -> tuple[str, str] | None:
        projected_positions = dict(self._positions_by_account_market)
        projected_positions.update(projected_by_key)
        unrealized = _d(0)
        exposure = _d(0)
        for pkey, position in projected_positions.items():
            if not pkey.startswith(f"{account.account_id}:"):
                continue
            mark = self._lookup_price(position.market, as_of) or position.mark_price
            unrealized += self._unrealized_delta(position=position, mark_price=mark)
            exposure += abs(mark * position.quantity)
        equity = _q(projected_balance + unrealized)
        if exposure > account.risk_limits.max_exposure_notional:
            return ("MAX_EXPOSURE_EXCEEDED", "projected exposure exceeds max_exposure_notional")
        leverage = _d("999999999")
        if equity > _d(0):
            leverage = _q(exposure / equity)
        if leverage > account.risk_limits.max_leverage:
            return ("MAX_LEVERAGE_EXCEEDED", "projected leverage exceeds max_leverage")
        return None

    def _refresh_account(self, *, account: DemoTradingAccount, as_of: datetime) -> None:
        unrealized = _d(0)
        exposure = _d(0)
        for key, position in list(self._positions_by_account_market.items()):
            if not key.startswith(f"{account.account_id}:"):
                continue
            mark = self._lookup_price(position.market, as_of)
            if mark > _d(0):
                position.mark_price = mark
            position.unrealized_pnl = _q(self._unrealized_delta(position=position, mark_price=position.mark_price))
            position.updated_at = as_of
            unrealized += position.unrealized_pnl
            exposure += abs(position.mark_price * position.quantity)
        account.unrealized_pnl = _q(unrealized)
        account.exposure_notional = _q(exposure)
        account.equity = _q(account.balance + account.unrealized_pnl)
        if account.equity > account.peak_equity:
            account.peak_equity = account.equity
        if account.peak_equity > _d(0):
            drawdown = float((account.peak_equity - account.equity) / account.peak_equity)
            account.drawdown_pct = max(0.0, min(drawdown, 1.0))
        else:
            account.drawdown_pct = 0.0
        if account.equity > _d(0):
            account.leverage = _q(account.exposure_notional / account.equity) if account.exposure_notional > _d(0) else _d(0)
        else:
            account.leverage = _d("999999999")
        if account.drawdown_pct > account.risk_limits.max_drawdown_pct:
            account.status = "RISK_LOCKED_MAX_DRAWDOWN"
        account.updated_at = as_of

    def _reject_without_account(
        self,
        *,
        request: DemoTradingActionRequest,
        reference_price: Decimal,
        code: str,
        reason: str,
    ) -> DemoTradingOutcome:
        account_id = "unknown"
        self._order_counter += 1
        order = DemoTradingOrder(
            order_id=f"dt_ord_{self._order_counter:06d}",
            account_id=account_id,
            agent_id=request.agent_id,
            market=request.market,
            action=request.action,
            requested_quantity=request.quantity,
            stop_loss_price=request.stop_loss_price,
            take_profit_price=request.take_profit_price,
            reference_price=reference_price,
            status="REJECTED",
            rejection_code=code,
            rejection_reason=reason,
            submitted_at=request.submitted_at,
            processed_at=request.submitted_at,
        )
        self._orders.append(order)
        self._snapshot_counter += 1
        snapshot = DemoTradingAccountSnapshot(
            snapshot_id=f"dt_snap_{self._snapshot_counter:06d}",
            account_id=account_id,
            agent_id=request.agent_id,
            order_id=order.order_id,
            market=request.market,
            ts=request.submitted_at,
            balance=_d(0),
            realized_pnl=_d(0),
            unrealized_pnl=_d(0),
            equity=_d(0),
            peak_equity=_d(0),
            drawdown_pct=0.0,
            exposure_notional=_d(0),
            leverage=_d(0),
            risk_violations=1,
            status="ACTIVE",
            open_positions=[],
        )
        self._snapshots.append(snapshot)
        ledger = self._append_ledger(
            account_id=account_id,
            agent_id=request.agent_id,
            order_id=order.order_id,
            action=request.action,
            entry_type="ORDER_REJECTED",
            created_at=request.submitted_at,
            metadata={"status": "REJECTED", "rejection_code": code, "rejection_reason": reason},
        )
        return DemoTradingOutcome(order=order, fill=None, snapshot=snapshot, ledger_entry=ledger)

    def _reject(
        self,
        *,
        account: DemoTradingAccount,
        request: DemoTradingActionRequest,
        reference_price: Decimal,
        code: str,
        reason: str,
    ) -> DemoTradingOutcome:
        account.risk_violations += 1
        order = self._build_order(
            account=account,
            request=request,
            reference_price=reference_price,
            status="REJECTED",
            rejection_code=code,
            rejection_reason=reason,
        )
        self._orders.append(order)
        self._refresh_account(account=account, as_of=request.submitted_at)
        snapshot = self._build_snapshot(account=account, order=order, ts=request.submitted_at)
        self._snapshots.append(snapshot)
        ledger = self._append_ledger(
            account_id=account.account_id,
            agent_id=account.agent_id,
            order_id=order.order_id,
            action=order.action,
            entry_type="ORDER_REJECTED",
            created_at=request.submitted_at,
            metadata={"status": "REJECTED", "rejection_code": code, "rejection_reason": reason},
        )
        return DemoTradingOutcome(order=order, fill=None, snapshot=snapshot, ledger_entry=ledger)

    def _finalize_no_fill(
        self,
        *,
        account: DemoTradingAccount,
        order: DemoTradingOrder,
        request: DemoTradingActionRequest,
        entry_type: str,
    ) -> DemoTradingOutcome:
        self._orders.append(order)
        self._refresh_account(account=account, as_of=request.submitted_at)
        snapshot = self._build_snapshot(account=account, order=order, ts=request.submitted_at)
        self._snapshots.append(snapshot)
        ledger = self._append_ledger(
            account_id=account.account_id,
            agent_id=account.agent_id,
            order_id=order.order_id,
            action=order.action,
            entry_type=entry_type,  # type: ignore[arg-type]
            created_at=request.submitted_at,
            metadata={"status": order.status},
        )
        return DemoTradingOutcome(order=order, fill=None, snapshot=snapshot, ledger_entry=ledger)

    def _finalize_fill(
        self,
        *,
        account: DemoTradingAccount,
        order: DemoTradingOrder,
        fill: DemoTradingFill,
        request: DemoTradingActionRequest,
    ) -> DemoTradingOutcome:
        self._orders.append(order)
        self._fills.append(fill)
        self._refresh_account(account=account, as_of=request.submitted_at)
        snapshot = self._build_snapshot(account=account, order=order, ts=request.submitted_at)
        self._snapshots.append(snapshot)
        ledger = self._append_ledger(
            account_id=account.account_id,
            agent_id=account.agent_id,
            order_id=order.order_id,
            action=order.action,
            entry_type="ORDER_FILLED",
            created_at=request.submitted_at,
            metadata={
                "status": order.status,
                "fill_id": fill.fill_id,
                "fee_paid": str(fill.fee_paid),
                "realized_pnl_delta": str(fill.realized_pnl_delta),
            },
        )
        return DemoTradingOutcome(order=order, fill=fill, snapshot=snapshot, ledger_entry=ledger)

    def _build_order(
        self,
        *,
        account: DemoTradingAccount,
        request: DemoTradingActionRequest,
        reference_price: Decimal,
        status: str,
        rejection_code: str | None = None,
        rejection_reason: str | None = None,
    ) -> DemoTradingOrder:
        self._order_counter += 1
        return DemoTradingOrder(
            order_id=f"dt_ord_{self._order_counter:06d}",
            account_id=account.account_id,
            agent_id=account.agent_id,
            market=request.market,
            action=request.action,
            requested_quantity=request.quantity,
            stop_loss_price=request.stop_loss_price,
            take_profit_price=request.take_profit_price,
            reference_price=reference_price,
            status=status,  # type: ignore[arg-type]
            rejection_code=rejection_code,
            rejection_reason=rejection_reason,
            submitted_at=request.submitted_at,
            processed_at=request.submitted_at,
        )

    def _build_fill(
        self,
        *,
        order: DemoTradingOrder,
        account: DemoTradingAccount,
        quantity: Decimal,
        trade_side: str,
        reference_price: Decimal,
        fill_price: Decimal,
        fee_paid: Decimal,
        realized_pnl_delta: Decimal,
        filled_at: datetime,
    ) -> DemoTradingFill:
        self._fill_counter += 1
        return DemoTradingFill(
            fill_id=f"dt_fill_{self._fill_counter:06d}",
            order_id=order.order_id,
            account_id=account.account_id,
            agent_id=account.agent_id,
            market=order.market,
            side=trade_side,  # type: ignore[arg-type]
            quantity=quantity,
            reference_price=reference_price,
            fill_price=fill_price,
            slippage_amount=_q(fill_price - reference_price),
            fee_paid=fee_paid,
            realized_pnl_delta=realized_pnl_delta,
            filled_at=filled_at,
        )

    def _build_snapshot(self, *, account: DemoTradingAccount, order: DemoTradingOrder, ts: datetime) -> DemoTradingAccountSnapshot:
        self._snapshot_counter += 1
        positions = [
            row
            for _, row in sorted(self._positions_by_account_market.items())
            if row.account_id == account.account_id
        ]
        return DemoTradingAccountSnapshot(
            snapshot_id=f"dt_snap_{self._snapshot_counter:06d}",
            account_id=account.account_id,
            agent_id=account.agent_id,
            order_id=order.order_id,
            market=order.market,
            ts=ts,
            balance=account.balance,
            realized_pnl=account.realized_pnl,
            unrealized_pnl=account.unrealized_pnl,
            equity=account.equity,
            peak_equity=account.peak_equity,
            drawdown_pct=account.drawdown_pct,
            exposure_notional=account.exposure_notional,
            leverage=account.leverage,
            risk_violations=account.risk_violations,
            status=account.status,
            open_positions=positions,
        )

    def _append_ledger(
        self,
        *,
        account_id: str,
        agent_id: str,
        order_id: str,
        action: str,
        entry_type: str,
        created_at: datetime,
        metadata: dict[str, Any],
    ) -> DemoTradingLedgerEntry:
        self._ledger_counter += 1
        previous = self._ledger[-1].entry_hash if self._ledger else None
        hash_payload = {
            "sequence_number": self._ledger_counter,
            "created_at": created_at.isoformat(),
            "account_id": account_id,
            "agent_id": agent_id,
            "order_id": order_id,
            "action": action,
            "entry_type": entry_type,
            "previous_entry_hash": previous,
            "metadata": metadata,
        }
        entry_hash = canonical_json_hash(hash_payload)
        entry = DemoTradingLedgerEntry(
            ledger_entry_id=f"dt_ledger_{self._ledger_counter:06d}",
            sequence_number=self._ledger_counter,
            created_at=created_at,
            account_id=account_id,
            agent_id=agent_id,
            order_id=order_id,
            action=action,  # type: ignore[arg-type]
            entry_type=entry_type,  # type: ignore[arg-type]
            previous_entry_hash=previous,
            entry_hash=entry_hash,
            metadata=metadata,
        )
        self._ledger.append(entry)
        return entry

    def _position_key(self, account_id: str, market: str) -> str:
        return f"{account_id}:{market}"

    def _lookup_price(self, market: str, ts: datetime) -> Decimal:
        by_ts = self._price_fixtures.get(market, {})
        return by_ts.get(ts, _d(0))

    def _all_fixture_timestamps(self) -> set[datetime]:
        values: set[datetime] = set()
        for by_ts in self._price_fixtures.values():
            values.update(by_ts.keys())
        return values

    def _apply_slippage(self, reference_price: Decimal, trade_side: str, slippage_bps: float) -> Decimal:
        slip_ratio = _d(slippage_bps) / _d(10000)
        if trade_side == "BUY":
            return _q(reference_price * (_d(1) + slip_ratio))
        return _q(reference_price * (_d(1) - slip_ratio))

    def _fee(self, notional: Decimal, fee_bps: float) -> Decimal:
        return _q(notional * _d(fee_bps) / _d(10000))

    def _unrealized_delta(self, *, position: DemoTradingPosition, mark_price: Decimal) -> Decimal:
        if position.side == "LONG":
            return _q((mark_price - position.entry_price) * position.quantity)
        return _q((position.entry_price - mark_price) * position.quantity)

    def _realized_delta(self, *, position: DemoTradingPosition, fill_price: Decimal, quantity: Decimal) -> Decimal:
        if position.side == "LONG":
            return _q((fill_price - position.entry_price) * quantity)
        return _q((position.entry_price - fill_price) * quantity)

    def _write_json(self, path: Path, payload: Any) -> None:
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
