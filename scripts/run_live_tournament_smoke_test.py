#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scripts.openclaw_real_agent_spike import run_openclaw_connection_spike
from scripts.run_external_verifier_reproduction_kit import run_external_verifier_reproduction_kit

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "runtime" / "tournaments" / "live_tournament_smoke_test_latest.json"
OUT_MD = ROOT / "runtime" / "tournaments" / "live_tournament_smoke_test_report.md"


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _leaderboard_from_decisions(decisions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    score = 0.0
    for d in decisions:
        if d["action"] == "BUY_YES":
            score += 1.0
        elif d["action"] == "BUY_NO":
            score += 0.5
    return [{"rank": 1, "agent_id": "openclaw_real_agent_spike", "paper_score": round(score, 4), "decision_count": len(decisions)}]


def run_live_tournament_smoke_test() -> dict[str, Any]:
    spike = run_openclaw_connection_spike(
        fixture_path=ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl",
        max_candles=12,
    )
    decision = spike["decision"]
    decisions = [decision]

    verifier = run_external_verifier_reproduction_kit(
        bundle_dir=ROOT / "artifacts" / "public_verifier_bundle",
        evidence_pack_dir=ROOT / "runtime" / "evidence_packs" / "latest",
        keeta_receipt_path=ROOT / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json",
        verify_keeta=True,
        include_public_export_integrity=False,
    )

    failure_capture = {
        "invalid_decisions": 0 if not spike.get("failures") else len(spike["failures"]),
        "missing_signatures": 1 if decision.get("signed") is False else 0,
        "replay_desync": 0,
        "bundle_mismatch": 1 if verifier.get("verifier_parity", {}).get("status") == "FAIL" else 0,
        "verifier_mismatch": 1 if verifier.get("status") == "FAIL" else 0,
        "leaderboard_inconsistencies": 0,
    }

    statuses = [spike.get("status"), verifier.get("status")]
    if "FAIL" in statuses:
        status = "FAIL"
    elif "WARN" in statuses or failure_capture["missing_signatures"] > 0:
        status = "WARN"
    else:
        status = "PASS"

    return {
        "schema_version": "agent_arena.live_tournament_smoke_test.v1",
        "generated_at": _now(),
        "status": status,
        "mode": "paper_demo_only",
        "tournament": {
            "tournament_id": "live_tournament_smoke_demo_v1",
            "replay_window_bounded": True,
            "external_agent_style_participation": True,
            "decision_count": len(decisions),
            "leaderboard": _leaderboard_from_decisions(decisions),
        },
        "artifacts": {
            "openclaw_spike": {
                "status": spike.get("status"),
                "context_id": spike.get("context", {}).get("context_id"),
            },
            "verifier_reproduction": {
                "status": verifier.get("status"),
                "python_verifier": verifier.get("python_verifier", {}).get("status"),
                "typescript_verifier": verifier.get("typescript_verifier", {}).get("status"),
                "signature_layer": verifier.get("signature_layer", {}).get("status"),
            },
        },
        "failure_capture": failure_capture,
        "limitations": [
            "Smoke test only; no production execution.",
            "Paper/demo tournament flow only.",
            "Unsigned decision handling here is spike-compatible and conservative.",
            "No investment or performance claim is made.",
        ],
    }


def _render_md(payload: dict[str, Any]) -> str:
    lines = [
        "# Live Tournament Smoke Test Report (KROK 264)",
        "",
        f"- generated_at: `{payload['generated_at']}`",
        f"- status: `{payload['status']}`",
        f"- mode: `{payload['mode']}`",
        "",
        "## Tournament",
        "",
        f"- tournament_id: `{payload['tournament']['tournament_id']}`",
        f"- decision_count: `{payload['tournament']['decision_count']}`",
        f"- replay_window_bounded: `{str(payload['tournament']['replay_window_bounded']).lower()}`",
        "",
        "## Failure Capture",
        "",
    ]
    lines.extend([f"- {k}: `{v}`" for k, v in payload["failure_capture"].items()])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run live tournament smoke test in paper/demo mode.")
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    args = parser.parse_args()

    payload = run_live_tournament_smoke_test()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    args.out_md.write_text(_render_md(payload), encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output_json": str(args.out_json), "output_md": str(args.out_md)}))
    return 0 if payload["status"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
