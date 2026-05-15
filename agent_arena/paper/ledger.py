from __future__ import annotations

from pathlib import Path
from typing import Any

from agent_arena.storage.jsonl_store import append_jsonl


def append_orders(path: Path, orders: list[dict[str, Any]]) -> None:
    for order in orders:
        append_jsonl(path, order)


def append_fills(path: Path, fills: list[dict[str, Any]]) -> None:
    for fill in fills:
        append_jsonl(path, fill)


def append_snapshots(path: Path, snapshots: list[dict[str, Any]]) -> None:
    for snapshot in snapshots:
        append_jsonl(path, snapshot)

