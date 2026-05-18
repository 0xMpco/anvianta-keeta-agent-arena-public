from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.dashboard_export import build_dashboard_state, render_dashboard_state_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AGENTS = ROOT / "runtime" / "agents" / "agents_v1.json"
DEFAULT_LEADERBOARD = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
DEFAULT_DECISIONS = ROOT / "runtime" / "decisions" / "decisions_v1.jsonl"
DEFAULT_ROUND = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"
DEFAULT_MANIFEST = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
DEFAULT_CHAIN_VALIDATION = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"
DEFAULT_SDK_DEMO = ROOT / "runtime" / "sdk_demo" / "sdk_demo_result_v1.json"
DEFAULT_REPLAY_METADATA = ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json"
DEFAULT_REPLAY_DECISIONS = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"
DEFAULT_REPLAY_ORDERS = ROOT / "runtime" / "replay_runs" / "orders_replay_v1.jsonl"
DEFAULT_REPLAY_FILLS = ROOT / "runtime" / "replay_runs" / "fills_replay_v1.jsonl"
DEFAULT_REPLAY_LEADERBOARD = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json"
DEFAULT_REPLAY_RESULT = ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json"
DEFAULT_KEETA_ANCHOR = ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json"
DEFAULT_KEETA_BRIDGE_DRY_RUN = ROOT / "runtime" / "keeta" / "keeta_bridge_dry_run_v1.json"
DEFAULT_KEETA_SDK_INTROSPECTION = ROOT / "runtime" / "keeta" / "keeta_sdk_introspection_v1.json"
DEFAULT_KEETA_TESTNET_SUBMIT = ROOT / "runtime" / "keeta" / "keeta_testnet_submit_result_v1.json"
DEFAULT_TOKEN_SPEC = ROOT / "runtime" / "token" / "token_utility_spec_v1.json"
DEFAULT_TOKEN_STAKES = ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json"
DEFAULT_TOURNAMENT_PREVIEW = ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json"
DEFAULT_REPUTATION_PROFILES = ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json"
DEFAULT_OUT_JSON = ROOT / "runtime" / "dashboard" / "dashboard_state_v1.json"
DEFAULT_OUT_MD = ROOT / "runtime" / "dashboard" / "dashboard_state_report.md"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build frontend-friendly dashboard state export.")
    parser.add_argument("--agents", default=str(DEFAULT_AGENTS))
    parser.add_argument("--leaderboard", default=str(DEFAULT_LEADERBOARD))
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--round", default=str(DEFAULT_ROUND))
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--chain-validation", default=str(DEFAULT_CHAIN_VALIDATION))
    parser.add_argument("--sdk-demo", default=str(DEFAULT_SDK_DEMO))
    parser.add_argument("--replay-metadata", default=str(DEFAULT_REPLAY_METADATA))
    parser.add_argument("--replay-decisions", default=str(DEFAULT_REPLAY_DECISIONS))
    parser.add_argument("--replay-orders", default=str(DEFAULT_REPLAY_ORDERS))
    parser.add_argument("--replay-fills", default=str(DEFAULT_REPLAY_FILLS))
    parser.add_argument("--replay-leaderboard", default=str(DEFAULT_REPLAY_LEADERBOARD))
    parser.add_argument("--replay-result", default=str(DEFAULT_REPLAY_RESULT))
    parser.add_argument("--keeta-anchor", default=str(DEFAULT_KEETA_ANCHOR))
    parser.add_argument("--keeta-bridge-dry-run", default=str(DEFAULT_KEETA_BRIDGE_DRY_RUN))
    parser.add_argument("--keeta-sdk-introspection", default=str(DEFAULT_KEETA_SDK_INTROSPECTION))
    parser.add_argument("--keeta-testnet-submit", default=str(DEFAULT_KEETA_TESTNET_SUBMIT))
    parser.add_argument("--token-spec", default=str(DEFAULT_TOKEN_SPEC))
    parser.add_argument("--token-stakes", default=str(DEFAULT_TOKEN_STAKES))
    parser.add_argument("--tournament-preview", default=str(DEFAULT_TOURNAMENT_PREVIEW))
    parser.add_argument("--reputation-profiles", default=str(DEFAULT_REPUTATION_PROFILES))
    parser.add_argument("--output-json", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--output-md", default=str(DEFAULT_OUT_MD))
    args = parser.parse_args()

    state = build_dashboard_state(
        agents_path=Path(args.agents),
        leaderboard_path=Path(args.leaderboard),
        decisions_path=Path(args.decisions),
        paper_round_result_path=Path(args.round),
        round_manifest_path=Path(args.manifest),
        manifest_chain_validation_path=Path(args.chain_validation),
        sdk_demo_result_path=Path(args.sdk_demo),
        replay_window_metadata_path=Path(args.replay_metadata),
        replay_decisions_path=Path(args.replay_decisions),
        replay_orders_path=Path(args.replay_orders),
        replay_fills_path=Path(args.replay_fills),
        replay_leaderboard_path=Path(args.replay_leaderboard),
        replay_round_result_path=Path(args.replay_result),
        keeta_anchor_event_path=Path(args.keeta_anchor),
        keeta_bridge_dry_run_path=Path(args.keeta_bridge_dry_run),
        keeta_sdk_introspection_path=Path(args.keeta_sdk_introspection),
        keeta_testnet_submit_path=Path(args.keeta_testnet_submit),
        token_utility_spec_path=Path(args.token_spec),
        token_stakes_preview_path=Path(args.token_stakes),
        tournament_preview_path=Path(args.tournament_preview),
        reputation_profiles_path=Path(args.reputation_profiles),
    )
    out_json = Path(args.output_json)
    out_md = Path(args.output_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(state.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    out_md.write_text(render_dashboard_state_report(state), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "OK",
                "output_json": str(out_json),
                "output_md": str(out_md),
                "leaderboard_rows": len(state.leaderboard),
                "manifest_hash": state.proof_layer.get("manifest_hash_full"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
