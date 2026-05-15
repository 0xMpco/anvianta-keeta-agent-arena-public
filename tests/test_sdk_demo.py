from __future__ import annotations

import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHAIN = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"
RESULT_JSON = ROOT / "runtime" / "sdk_demo" / "sdk_demo_result_v1.json"
REPORT_MD = ROOT / "runtime" / "sdk_demo" / "sdk_demo_report.md"


def _line_count(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for _ in path.open("r", encoding="utf-8"))


def test_sdk_demo_produces_expected_artifacts() -> None:
    before = _line_count(CHAIN)
    done = subprocess.run(
        ["bin/agent-arena-run-sdk-demo"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(done.stdout)
    assert payload["status"] == "OK"
    assert payload["manifest_chain_status"] == "PASS"
    assert RESULT_JSON.exists()
    assert REPORT_MD.exists()
    out = json.loads(RESULT_JSON.read_text(encoding="utf-8"))
    assert len(out["submitted_decisions"]) == 3

    done2 = subprocess.run(
        ["bin/agent-arena-run-sdk-demo"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload2 = json.loads(done2.stdout)
    assert payload2["status"] == "OK"
    assert payload2["manifest_chain_status"] == "PASS"
    after = _line_count(CHAIN)
    # Append-only ledgers and manifest chain grow by design across repeated demos.
    assert after >= before + 2

