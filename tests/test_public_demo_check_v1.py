from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_public_demo_check_outputs_files() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "scripts.run_public_demo_check"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    assert done.returncode == 0
    json_path = ROOT / "runtime" / "demo" / "public_demo_check_latest.json"
    md_path = ROOT / "runtime" / "demo" / "public_demo_check_report.md"
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_arena.public_demo_check.v1"
    assert md_path.exists()
