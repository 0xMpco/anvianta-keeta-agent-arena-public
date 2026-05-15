from __future__ import annotations

import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULT_JSON = ROOT / "runtime" / "demo" / "full_demo_result_v1.json"
REPORT_MD = ROOT / "runtime" / "demo" / "full_demo_report.md"


def test_full_demo_command_builds_result_and_report() -> None:
    done = subprocess.run(
        ["bin/agent-arena-run-full-demo", "--rows", "25", "--decision-rows", "20"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    cli = json.loads(done.stdout)
    assert cli["status"] == "OK"
    assert RESULT_JSON.exists()
    assert REPORT_MD.exists()

    payload = json.loads(RESULT_JSON.read_text(encoding="utf-8"))
    required_top_level = {
        "schema_version",
        "status",
        "inputs",
        "summary",
        "steps",
        "artifacts",
        "api",
        "safety_guards",
        "disclaimers",
    }
    assert required_top_level.issubset(set(payload.keys()))

    required_summary = {
        "project_name",
        "tagline",
        "replay_rows",
        "replay_decisions",
        "replay_fills",
        "leaderboard_top_agent",
        "manifest_hash",
        "manifest_chain_status",
        "keeta_anchor_payload_hash",
        "anvi_status",
        "tournament_tiers",
        "reputation_profiles_count",
        "dashboard_state_path",
        "api_endpoint_path",
    }
    assert required_summary.issubset(set(payload["summary"].keys()))

    assert payload["summary"]["replay_rows"] >= 20
    assert payload["summary"]["manifest_chain_status"] == "PASS"
    assert payload["summary"]["anvi_status"] == "NOT_LAUNCHED"

    assert payload["disclaimers"] == [
        "no live trading",
        "no blockchain write",
        "no token launch",
        "local prototype only",
    ]

    guards = payload["safety_guards"]
    assert guards["no_live_trading"] is True
    assert guards["no_blockchain_write"] is True
    assert guards["no_token_launch"] is True
    assert guards["no_wallet_or_private_keys"] is True
    assert guards["local_prototype_only"] is True

    commands = [v.get("command", "") for v in payload["steps"].values()]
    forbidden = ["run_cycle.py", "wallet", "private_key", "broker", "live_trade"]
    for command in commands:
        lowered = command.lower()
        for word in forbidden:
            assert word not in lowered

    report = REPORT_MD.read_text(encoding="utf-8").lower()
    assert "full demo report" in report
    assert "project:" in report
    assert "replay rows:" in report
    assert "manifest hash:" in report
    assert "keeta anchor payload hash:" in report
    assert "no live trading" in report
    assert "no blockchain write" in report
    assert "no token launch" in report
    assert "local prototype only" in report
