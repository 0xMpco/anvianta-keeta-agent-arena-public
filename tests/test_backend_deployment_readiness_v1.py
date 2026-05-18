from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_backend_deployment_readiness_json_parses() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "scripts.check_backend_deployment_readiness"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == 0
    path = ROOT / "runtime" / "deployment" / "backend_deployment_readiness_latest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_arena.backend_deployment_readiness.v1"
    assert isinstance(payload["reviewer_endpoints"], list)
