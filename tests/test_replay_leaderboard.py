from __future__ import annotations

import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPLAY_LB = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json"


def test_replay_leaderboard_builds() -> None:
    subprocess.run(["python3", "-m", "scripts.build_replay_window", "--rows", "30"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run(["python3", "-m", "scripts.submit_replay_sample_decisions", "--rows", "20"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run(["python3", "-m", "scripts.run_paper_round", "--context-source", "replay"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    done = subprocess.run(["python3", "-m", "scripts.build_leaderboard", "--mode", "replay"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    payload = json.loads(done.stdout)
    assert payload["status"] == "OK"
    assert REPLAY_LB.exists()
    leaderboard = json.loads(REPLAY_LB.read_text(encoding="utf-8"))
    assert isinstance(leaderboard.get("rows"), list)

