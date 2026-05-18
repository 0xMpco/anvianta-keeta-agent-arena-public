from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPLAY_LB = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json"


def test_activity_aware_leaderboard_flags_no_trade_and_ranks_by_adjusted_score() -> None:
    subprocess.run([sys.executable, "-m", "scripts.build_replay_window", "--rows", "30"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "scripts.submit_replay_sample_decisions", "--rows", "20"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "scripts.run_paper_round", "--context-source", "replay"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "scripts.build_leaderboard", "--mode", "replay"], cwd=str(ROOT), check=True, capture_output=True, text=True)

    payload = json.loads(REPLAY_LB.read_text(encoding="utf-8"))
    rows = payload["rows"]
    assert rows
    assert "minimum_trade_activity_rate" in payload
    assert "minimum_fill_count" in payload
    assert all("activity_adjusted_score" in row for row in rows)
    assert all("trade_activity_rate" in row for row in rows)
    assert all("no_trade_rate" in row for row in rows)

    by_agent = {row["agent_id"]: row for row in rows}
    no_trade = by_agent["sdk_no_trade_agent"]
    assert no_trade["fill_count"] == 0
    assert "INSUFFICIENT_ACTIVITY" in no_trade["activity_labels"]
    assert "NOT_A_TRADING_WINNER" in no_trade["activity_labels"]
    assert no_trade["is_trading_activity_eligible"] is False

    eligible_rows = [row for row in rows if row.get("is_trading_activity_eligible")]
    assert eligible_rows
    assert rows[0]["agent_id"] != "sdk_no_trade_agent"
