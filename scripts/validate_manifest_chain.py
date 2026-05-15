from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.manifest_chain import (
    render_manifest_chain_validation_report,
    validate_manifest_chain,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHAIN = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"
DEFAULT_OUT_MD = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_report.md"
DEFAULT_OUT_JSON = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate local append-only round manifest chain.")
    parser.add_argument("--manifest-chain", default=str(DEFAULT_CHAIN))
    parser.add_argument("--output-md", default=str(DEFAULT_OUT_MD))
    parser.add_argument("--output-json", default=str(DEFAULT_OUT_JSON))
    args = parser.parse_args()

    result = validate_manifest_chain(Path(args.manifest_chain))
    out_md = Path(args.output_md)
    out_json = Path(args.output_json)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_manifest_chain_validation_report(result), encoding="utf-8")
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "status": result["status"],
                "entry_count": result["entry_count"],
                "latest_round_manifest_hash": result["latest_round_manifest_hash"],
                "output_md": str(out_md),
                "output_json": str(out_json),
            },
            indent=2,
        )
    )
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
