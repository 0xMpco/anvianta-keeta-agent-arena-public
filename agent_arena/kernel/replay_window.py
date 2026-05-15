from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.kernel.context_loader import DEFAULT_TRADING_CORE_CONTEXT_ROWS, load_context_source_rows
from agent_arena.kernel.context_projector import project_trading_core_row


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def build_replay_window(
    *,
    source_path: Path = DEFAULT_TRADING_CORE_CONTEXT_ROWS,
    rows: int = 100,
    start_index: int = 0,
    symbol: str = "BTCUSDT",
    output_path: Path,
    metadata_path: Path,
) -> dict[str, Any]:
    if rows <= 0:
        raise ValueError("rows must be > 0")
    if start_index < 0:
        raise ValueError("start_index must be >= 0")
    requested = int(rows)
    offset = int(start_index)
    symbol_norm = symbol.upper().strip()
    # Read a larger window when symbol filtering is used, then trim deterministically.
    scan_limit = max(requested * 10, requested)
    source_rows = load_context_source_rows(source_path, limit=scan_limit, offset=offset)
    if not source_rows:
        raise ValueError("No source rows available for requested start_index.")

    projected = []
    source_indices = []
    for source_idx, row in source_rows:
        if symbol_norm and str(row.get("symbol") or "").upper() != symbol_norm:
            continue
        projected.append(project_trading_core_row(row, source_path=source_path, source_row_index=source_idx))
        source_indices.append(source_idx)
        if len(projected) >= requested:
            break
    if not projected:
        raise ValueError(f"No rows for symbol {symbol_norm} in selected source range.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        for ctx in projected:
            fh.write(json.dumps(ctx.model_dump(mode="json"), ensure_ascii=True, sort_keys=True) + "\n")

    context_ids = [ctx.context_id for ctx in projected]
    metadata = {
        "schema_version": "agent_arena.replay_window_metadata.v1",
        "source_path": str(source_path),
        "source_sha256": _sha256_file(source_path),
        "source_file_size": source_path.stat().st_size,
        "row_count_requested": requested,
        "row_count_written": len(projected),
        "start_index": offset,
        "end_index": source_indices[-1],
        "first_base_ts": projected[0].base_ts.isoformat().replace("+00:00", "Z"),
        "last_base_ts": projected[-1].base_ts.isoformat().replace("+00:00", "Z"),
        "context_ids": context_ids,
        "projection_schema_version": "agent_arena.market_context.v1",
        "no_lookahead_policy": "Project approved MarketContextV1 fields only, no future/outcome/live-account fields.",
        "symbol": symbol_norm,
        "generated_at": _utc_now(),
    }
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return metadata


def render_replay_window_report(*, metadata: dict[str, Any], output_path: Path) -> str:
    lines = [
        "# Replay Window Report",
        "",
        f"- Generated at: `{metadata.get('generated_at')}`",
        f"- Source path: `{metadata.get('source_path')}`",
        f"- Output path: `{output_path}`",
        f"- Symbol: `{metadata.get('symbol')}`",
        f"- Requested rows: `{metadata.get('row_count_requested')}`",
        f"- Written rows: `{metadata.get('row_count_written')}`",
        f"- Start index: `{metadata.get('start_index')}`",
        f"- End index: `{metadata.get('end_index')}`",
        f"- First timestamp: `{metadata.get('first_base_ts')}`",
        f"- Last timestamp: `{metadata.get('last_base_ts')}`",
        "",
        "## Safety",
        "",
        "- Trading Core read-only source usage.",
        "- Reuses MarketContextV1 projector and forbidden-field checks.",
        "- No live execution or account mutation paths.",
    ]
    return "\n".join(lines) + "\n"

