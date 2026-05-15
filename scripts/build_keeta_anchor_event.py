from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.keeta_anchor import build_keeta_anchor_event, render_keeta_anchor_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
DEFAULT_CHAIN = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"
DEFAULT_CHAIN_VALIDATION = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"
DEFAULT_OUT_JSON = ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json"
DEFAULT_OUT_MD = ROOT / "runtime" / "keeta" / "keeta_anchor_event_report.md"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build local off-chain Keeta proof anchor event from manifest + chain artifacts.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--chain", default=str(DEFAULT_CHAIN))
    parser.add_argument("--chain-validation", default=str(DEFAULT_CHAIN_VALIDATION))
    parser.add_argument("--environment", choices=["local_spec", "testnet_placeholder", "mainnet_placeholder"], default="local_spec")
    parser.add_argument("--anchor-type", choices=["ROUND_MANIFEST", "MANIFEST_CHAIN_CHECKPOINT", "REPLAY_ROUND"], default="ROUND_MANIFEST")
    parser.add_argument("--output-json", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--output-md", default=str(DEFAULT_OUT_MD))
    args = parser.parse_args()

    anchor = build_keeta_anchor_event(
        manifest_path=Path(args.manifest),
        chain_path=Path(args.chain),
        chain_validation_path=Path(args.chain_validation),
        environment=args.environment,
        anchor_type=args.anchor_type,
    )
    out_json = Path(args.output_json)
    out_md = Path(args.output_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(anchor.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    out_md.write_text(render_keeta_anchor_report(anchor), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "OK",
                "output_json": str(out_json),
                "output_md": str(out_md),
                "payload_hash": anchor.payload_hash,
                "tx_status": anchor.tx_status,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

