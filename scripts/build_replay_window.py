from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.context_loader import DEFAULT_TRADING_CORE_CONTEXT_ROWS
from agent_arena.kernel.replay_window import build_replay_window, render_replay_window_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "runtime" / "contexts" / "replay_window_v1.jsonl"
DEFAULT_REPORT = ROOT / "runtime" / "contexts" / "replay_window_report.md"
DEFAULT_METADATA = ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build no-lookahead historical replay window from Trading Core canonical data.")
    parser.add_argument("--source", default=str(DEFAULT_TRADING_CORE_CONTEXT_ROWS))
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--metadata", default=str(DEFAULT_METADATA))
    args = parser.parse_args()

    output_path = Path(args.output)
    metadata_path = Path(args.metadata)
    report_path = Path(args.report)

    metadata = build_replay_window(
        source_path=Path(args.source),
        rows=int(args.rows),
        start_index=int(args.start_index),
        symbol=str(args.symbol),
        output_path=output_path,
        metadata_path=metadata_path,
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_replay_window_report(metadata=metadata, output_path=output_path), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "OK",
                "output": str(output_path),
                "metadata": str(metadata_path),
                "report": str(report_path),
                "row_count_written": metadata["row_count_written"],
                "first_base_ts": metadata["first_base_ts"],
                "last_base_ts": metadata["last_base_ts"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

