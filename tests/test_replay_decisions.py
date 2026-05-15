from __future__ import annotations

import json
import subprocess
from pathlib import Path

from agent_arena.storage.jsonl_store import read_jsonl


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"


def test_replay_sample_decisions_generated() -> None:
    subprocess.run(
        ["python3", "-m", "scripts.build_replay_window", "--rows", "20"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["python3", "-m", "scripts.submit_replay_sample_decisions", "--rows", "20"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    rows = read_jsonl(OUT)
    assert len(rows) == 60
    agents = {row["decision"]["agent_id"] for row in rows}
    assert {"sdk_no_trade_agent", "sdk_momentum_agent", "sdk_contrarian_agent"} <= agents
    actions = {row["decision"]["action"] for row in rows}
    assert "NO_TRADE" in actions

