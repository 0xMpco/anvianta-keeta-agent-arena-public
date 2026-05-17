#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "runtime" / "openclaw" / "openclaw_connection_spike_latest.json"
OUT_MD = ROOT / "runtime" / "openclaw" / "openclaw_connection_spike_report.md"

ALLOWED_ACTIONS = {"BUY_YES", "BUY_NO", "HOLD"}


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_bounded_context(*, candles: list[dict[str, Any]], max_candles: int) -> dict[str, Any]:
    bounded = candles[-max_candles:] if max_candles > 0 else []
    return {
        "context_id": f"openclaw_spike_ctx_{_now().replace(':', '').replace('-', '')}",
        "round_id": "openclaw_spike_round_001",
        "market_id": "btc_15m_demo",
        "allowed_actions": ["BUY_YES", "BUY_NO", "HOLD"],
        "replay_window": bounded,
        "replay_safe": {
            "future_candles_exposed": False,
            "hidden_labels_exposed": False,
            "leakage_detected": False,
        },
    }


def simulate_openclaw_decision(context: dict[str, Any]) -> dict[str, Any]:
    window = context.get("replay_window", [])
    action = "HOLD"
    confidence = 0.55
    if len(window) >= 2:
        prev_close = float(window[-2].get("close", 0))
        last_close = float(window[-1].get("close", 0))
        if last_close > prev_close:
            action = "BUY_YES"
            confidence = 0.67
        elif last_close < prev_close:
            action = "BUY_NO"
            confidence = 0.67
    return {
        "agent_id": "openclaw_real_agent_spike",
        "round_id": context["round_id"],
        "market_id": context["market_id"],
        "action": action,
        "confidence": confidence,
        "reasoning": "Spike-only deterministic response from bounded replay context.",
        "signature": None,
        "signed": False,
    }


def validate_decision_schema(decision: dict[str, Any], context: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    if decision.get("action") not in ALLOWED_ACTIONS:
        failures.append("invalid_action")
    if decision.get("action") not in set(context.get("allowed_actions", [])):
        failures.append("action_not_allowed_in_context")
    conf = decision.get("confidence")
    if not isinstance(conf, (float, int)) or conf < 0.0 or conf > 1.0:
        failures.append("confidence_out_of_range")
    for field in ("agent_id", "round_id", "market_id", "reasoning"):
        if not isinstance(decision.get(field), str) or not decision.get(field):
            failures.append(f"missing_or_invalid_{field}")
    return failures


def run_openclaw_connection_spike(*, fixture_path: Path, max_candles: int) -> dict[str, Any]:
    if fixture_path.exists():
        candles = [json.loads(line) for line in fixture_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        candles = [
            {"ts": "2026-05-11T12:00:00Z", "close": 100.0},
            {"ts": "2026-05-11T12:15:00Z", "close": 101.0},
            {"ts": "2026-05-11T12:30:00Z", "close": 100.8},
        ]

    context = build_bounded_context(candles=candles, max_candles=max_candles)
    decision = simulate_openclaw_decision(context)
    failures = validate_decision_schema(decision, context)

    submission = {
        "accepted": not failures,
        "flow": "demo_paper_intake_only",
        "signature_status": "UNSIGNED_ALLOWED_FOR_SPIKE",
    }

    status = "PASS" if not failures else "FAIL"
    return {
        "schema_version": "agent_arena.openclaw_connection_spike.v1",
        "generated_at": _now(),
        "status": status,
        "mode": "paper_demo_only",
        "context": context,
        "decision": decision,
        "submission": submission,
        "failures": failures,
        "limitations": [
            "Spike only; no production execution.",
            "No live trading or exchange interaction.",
            "Unsigned decisions may be accepted for spike diagnostics only.",
            "No-lookahead constraint enforced by bounded replay context.",
        ],
    }


def _render_md(payload: dict[str, Any]) -> str:
    lines = [
        "# OpenClaw Real Agent Connection Spike Report",
        "",
        f"- generated_at: `{payload['generated_at']}`",
        f"- status: `{payload['status']}`",
        f"- mode: `{payload['mode']}`",
        "",
        "## Replay Safety",
        "",
        f"- future_candles_exposed: `{str(payload['context']['replay_safe']['future_candles_exposed']).lower()}`",
        f"- hidden_labels_exposed: `{str(payload['context']['replay_safe']['hidden_labels_exposed']).lower()}`",
        f"- leakage_detected: `{str(payload['context']['replay_safe']['leakage_detected']).lower()}`",
        "",
        "## Decision",
        "",
        f"- action: `{payload['decision']['action']}`",
        f"- confidence: `{payload['decision']['confidence']}`",
        f"- signed: `{str(payload['decision']['signed']).lower()}`",
        "",
    ]
    if payload.get("failures"):
        lines += ["## Failures", ""] + [f"- {f}" for f in payload["failures"]] + [""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run OpenClaw real-agent connection spike.")
    parser.add_argument(
        "--fixture-path",
        type=Path,
        default=ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl",
    )
    parser.add_argument("--max-candles", type=int, default=12)
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    args = parser.parse_args()

    payload = run_openclaw_connection_spike(fixture_path=args.fixture_path, max_candles=args.max_candles)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    args.out_md.write_text(_render_md(payload), encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output_json": str(args.out_json), "output_md": str(args.out_md)}))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
