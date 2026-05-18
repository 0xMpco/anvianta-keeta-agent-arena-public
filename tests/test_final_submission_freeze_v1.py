from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_final_submission_freeze_outputs_json() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "scripts.build_final_hackathon_submission_freeze"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    assert done.returncode == 0
    out = ROOT / "runtime" / "submission" / "final_hackathon_submission_freeze_latest.json"
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_arena.final_hackathon_submission_freeze.v1"
    assert "checklist" in payload
