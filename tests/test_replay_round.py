from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from agent_arena.storage.jsonl_store import read_jsonl


ROOT = Path(__file__).resolve().parents[1]
REPLAY_DIR = ROOT / "runtime" / "replay_runs"
FIXTURE_RESULT = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"


def test_replay_round_runs_and_separate_outputs() -> None:
    subprocess.run([sys.executable, "-m", "scripts.build_replay_window", "--rows", "30"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "scripts.submit_replay_sample_decisions", "--rows", "20"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    done = subprocess.run(
        [sys.executable, "-m", "scripts.run_paper_round", "--context-source", "replay"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(done.stdout)
    assert payload["status"] == "OK"
    assert (REPLAY_DIR / "orders_replay_v1.jsonl").exists()
    assert (REPLAY_DIR / "fills_replay_v1.jsonl").exists()
    assert (REPLAY_DIR / "account_snapshots_replay_v1.jsonl").exists()
    assert (REPLAY_DIR / "replay_round_result_v1.json").exists()
    assert FIXTURE_RESULT.exists()
    assert len(read_jsonl(REPLAY_DIR / "orders_replay_v1.jsonl")) >= 1


def test_replay_round_is_deterministic_same_inputs() -> None:
    subprocess.run([sys.executable, "-m", "scripts.build_replay_window", "--rows", "25"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "scripts.submit_replay_sample_decisions", "--rows", "15"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    a = subprocess.run([sys.executable, "-m", "scripts.run_paper_round", "--context-source", "replay"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    b = subprocess.run([sys.executable, "-m", "scripts.run_paper_round", "--context-source", "replay"], cwd=str(ROOT), check=True, capture_output=True, text=True)
    pa = json.loads(a.stdout)
    pb = json.loads(b.stdout)
    assert pa["round_id"] == pb["round_id"]


def test_fixture_mode_still_runs_default() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "scripts.run_paper_round"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(done.stdout)
    assert payload["status"] == "OK"
    assert payload["context_source"] == "fixture"
