from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


DEFAULT_TRADING_CORE_CONTEXT_ROWS = Path(
    "/Users/mapco/ai-lab/trading_core/runtime/features/canonical_research_features_with_macro_context_latest.jsonl"
)


def iter_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            data = json.loads(line)
            if isinstance(data, dict):
                yield data


def load_context_source_rows(path: Path = DEFAULT_TRADING_CORE_CONTEXT_ROWS, *, limit: int = 5, offset: int = 0) -> list[tuple[int, dict[str, Any]]]:
    if not path.exists():
        raise FileNotFoundError(f"Trading Core context source not found: {path}")
    rows: list[tuple[int, dict[str, Any]]] = []
    for index, row in enumerate(iter_jsonl(path)):
        if index < offset:
            continue
        rows.append((index, row))
        if len(rows) >= limit:
            break
    return rows
