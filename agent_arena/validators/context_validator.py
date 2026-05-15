from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


FORBIDDEN_CONTEXT_FIELDS_EXACT = {
    "api_key",
    "secret",
    "private_key",
    "wallet",
    "wallet_address",
    "wallet_balance",
    "account_balance",
    "account_equity",
    "equity",
    "balance",
    "position",
    "open_position",
    "order_id",
    "client_order_id",
    "broker_order_id",
    "provider_order_id",
    "execution_id",
    "exec_id",
    "trade_id",
    "fill_id",
}

FORBIDDEN_CONTEXT_FIELD_FRAGMENTS = (
    "future_",
    "forward_",
    "next_bar",
    "next_candle",
    "realized_pnl",
    "realized_outcome",
    "outcome",
    "pnl",
    "broker",
    "provider_order",
    "private_key",
    "api_key",
    "secret",
)


def forbidden_context_field_names(payload: Mapping[str, Any], prefix: str = "") -> list[str]:
    blocked: list[str] = []
    for key, value in payload.items():
        name = str(key)
        lowered = name.lower()
        dotted = f"{prefix}.{name}" if prefix else name
        if lowered in FORBIDDEN_CONTEXT_FIELDS_EXACT or any(fragment in lowered for fragment in FORBIDDEN_CONTEXT_FIELD_FRAGMENTS):
            blocked.append(dotted)
        if isinstance(value, Mapping):
            blocked.extend(forbidden_context_field_names(value, dotted))
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            for idx, item in enumerate(value):
                if isinstance(item, Mapping):
                    blocked.extend(forbidden_context_field_names(item, f"{dotted}[{idx}]"))
    return blocked


def assert_no_forbidden_context_fields(payload: Mapping[str, Any]) -> None:
    blocked = forbidden_context_field_names(payload)
    if blocked:
        joined = ", ".join(sorted(blocked))
        raise ValueError(f"Forbidden context fields detected: {joined}")
