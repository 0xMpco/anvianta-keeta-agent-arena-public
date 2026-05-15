from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.manifest_chain import append_manifest_chain_entry, latest_manifest_hash
from agent_arena.kernel.round_manifest import build_round_manifest, render_manifest_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"
DEFAULT_DECISIONS = ROOT / "runtime" / "decisions" / "decisions_v1.jsonl"
DEFAULT_ORDERS = ROOT / "runtime" / "paper_ledger" / "orders_v1.jsonl"
DEFAULT_FILLS = ROOT / "runtime" / "paper_ledger" / "fills_v1.jsonl"
DEFAULT_SNAPSHOTS = ROOT / "runtime" / "paper_ledger" / "account_snapshots_v1.jsonl"
DEFAULT_REGISTRY = ROOT / "runtime" / "agents" / "agents_v1.json"
DEFAULT_LEADERBOARD = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
DEFAULT_PAPER_RESULT = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"
DEFAULT_OUT_JSON = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
DEFAULT_OUT_MD = ROOT / "runtime" / "arena_rounds" / "round_manifest_report.md"
DEFAULT_CHAIN = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build deterministic round manifest for Signal Arena v1 proof layer.")
    parser.add_argument("--contexts", default=str(DEFAULT_CONTEXTS))
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--orders", default=str(DEFAULT_ORDERS))
    parser.add_argument("--fills", default=str(DEFAULT_FILLS))
    parser.add_argument("--snapshots", default=str(DEFAULT_SNAPSHOTS))
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument("--leaderboard", default=str(DEFAULT_LEADERBOARD))
    parser.add_argument("--paper-round-result", default=str(DEFAULT_PAPER_RESULT))
    parser.add_argument("--output-json", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--output-md", default=str(DEFAULT_OUT_MD))
    parser.add_argument("--manifest-chain", default=str(DEFAULT_CHAIN))
    parser.add_argument("--config-json", default="{}")
    parser.add_argument("--previous-round-manifest-hash", default=None)
    args = parser.parse_args()

    config_payload = json.loads(args.config_json)
    chain_path = Path(args.manifest_chain)
    previous_hash = args.previous_round_manifest_hash
    if previous_hash is None:
        previous_hash = latest_manifest_hash(chain_path)

    manifest = build_round_manifest(
        context_fixture_path=Path(args.contexts),
        decisions_path=Path(args.decisions),
        orders_path=Path(args.orders),
        fills_path=Path(args.fills),
        account_snapshots_path=Path(args.snapshots),
        agent_registry_path=Path(args.registry),
        leaderboard_path=Path(args.leaderboard),
        paper_round_result_path=Path(args.paper_round_result),
        config=config_payload,
        previous_round_manifest_hash=previous_hash,
    )
    out_json = Path(args.output_json)
    out_md = Path(args.output_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_manifest_report(manifest), encoding="utf-8")
    chain_entry = append_manifest_chain_entry(
        path=chain_path,
        round_id=manifest.round_id,
        round_manifest_path=out_json,
        round_manifest_hash=manifest.round_manifest_hash,
        previous_round_manifest_hash=manifest.previous_round_manifest_hash,
    )
    print(
        json.dumps(
            {
                "status": "OK",
                "round_id": manifest.round_id,
                "round_manifest_hash": manifest.round_manifest_hash,
                "previous_round_manifest_hash": manifest.previous_round_manifest_hash,
                "manifest_chain_path": str(chain_path),
                "manifest_chain_index": chain_entry["chain_index"],
                "output_json": str(out_json),
                "output_md": str(out_md),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
