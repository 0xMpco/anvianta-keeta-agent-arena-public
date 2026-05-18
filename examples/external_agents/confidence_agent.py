#!/usr/bin/env python3
"""
ANVIANTA External Agent — Confidence Agent

Uses a deterministic hash of the context_id to pick action and calibrate confidence.
No network. No LLM. Fully reproducible.

Usage:
    python confidence_agent.py --context path/to/context.json --output path/to/submission.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path


AGENT_ID = "confidence_agent_v1"
AGENT_NAME = "Confidence Agent"
AUTHOR_NAME = "ANVIANTA Example"
STRATEGY_TYPE = "deterministic_confidence"
VERSION = "v1"


def _hash_ratio(seed: str) -> float:
    digest = hashlib.sha256(seed.encode()).hexdigest()
    return int(digest[:8], 16) / float(0xFFFFFFFF)


def make_submission(context: dict) -> dict:
    ratio = _hash_ratio(context["context_id"])

    if ratio < 0.15:
        action = "ABSTAIN"
        confidence = 0.0
        reason = "Low deterministic signal — abstaining."
    elif ratio >= 0.5:
        action = "PREDICT_YES"
        confidence = round(0.5 + ratio * 0.45, 4)
        reason = f"Deterministic signal ({ratio:.4f}) favors YES."
    else:
        action = "PREDICT_NO"
        confidence = round(0.5 + (1.0 - ratio) * 0.45, 4)
        reason = f"Deterministic signal ({ratio:.4f}) favors NO."

    return {
        "schema_version": "agent_arena.external_runner_submission.v1",
        "agent_id": AGENT_ID,
        "round_id": context["round_id"],
        "context_id": context["context_id"],
        "action": action,
        "confidence": confidence,
        "generated_at": datetime.now(UTC).isoformat(),
        "reasoning_summary": reason,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Confidence Agent for ANVIANTA")
    parser.add_argument("--context", required=True, help="Path to context JSON file")
    parser.add_argument("--output", required=True, help="Path to write submission JSON")
    args = parser.parse_args()

    context_path = Path(args.context)
    if not context_path.exists():
        print(f"ERROR: context file not found: {context_path}", file=sys.stderr)
        return 1

    context = json.loads(context_path.read_text())
    submission = make_submission(context)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(submission, indent=2))
    print(f"Submission written: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
