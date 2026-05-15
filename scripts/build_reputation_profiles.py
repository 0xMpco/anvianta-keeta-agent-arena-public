from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.reputation import build_reputation_profiles, render_reputation_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPLAY_LB = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json"
DEFAULT_STAKES = ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json"
DEFAULT_TOURNAMENTS = ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json"
DEFAULT_AGENTS = ROOT / "runtime" / "agents" / "agents_v1.json"
DEFAULT_REPLAY_RESULT = ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json"
DEFAULT_OUT_JSON = ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json"
DEFAULT_OUT_MD = ROOT / "runtime" / "reputation" / "reputation_report.md"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build local deterministic reputation profiles v0.")
    parser.add_argument("--replay-leaderboard", default=str(DEFAULT_REPLAY_LB))
    parser.add_argument("--stakes", default=str(DEFAULT_STAKES))
    parser.add_argument("--tournaments", default=str(DEFAULT_TOURNAMENTS))
    parser.add_argument("--agents", default=str(DEFAULT_AGENTS))
    parser.add_argument("--replay-result", default=str(DEFAULT_REPLAY_RESULT))
    parser.add_argument("--output-json", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--output-md", default=str(DEFAULT_OUT_MD))
    args = parser.parse_args()

    payload = build_reputation_profiles(
        replay_leaderboard_path=Path(args.replay_leaderboard),
        stakes_path=Path(args.stakes),
        tournaments_path=Path(args.tournaments),
        agents_path=Path(args.agents),
        replay_round_result_path=Path(args.replay_result),
    )
    out_json = Path(args.output_json)
    out_md = Path(args.output_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    out_md.write_text(render_reputation_report(payload), encoding="utf-8")
    top = payload["profiles"][0] if payload.get("profiles") else {}
    print(
        json.dumps(
            {
                "status": "OK",
                "output_json": str(out_json),
                "output_md": str(out_md),
                "profile_count": len(payload.get("profiles", [])),
                "top_agent": top.get("agent_id"),
                "top_tier": top.get("reputation_tier"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

