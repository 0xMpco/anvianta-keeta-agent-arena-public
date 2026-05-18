#!/usr/bin/env python3
"""
ANVIANTA External Agent — Simple YES Agent

Always predicts YES with fixed confidence 0.7.
Standalone. No network. No LLM required.

Usage:
    python simple_yes_agent.py --context path/to/context.json --output path/to/submission.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path


AGENT_ID = "simple_yes_agent_v1"
AGENT_NAME = "Simple YES Agent"
AUTHOR_NAME = "ANVIANTA Example"
STRATEGY_TYPE = "always_yes"
VERSION = "v1"
CONFIDENCE = 0.7


def make_submission(context: dict) -> dict:
    return {
        "schema_version": "agent_arena.external_runner_submission.v1",
        "agent_id": AGENT_ID,
        "round_id": context["round_id"],
        "context_id": context["context_id"],
        "action": "PREDICT_YES",
        "confidence": CONFIDENCE,
        "generated_at": datetime.now(UTC).isoformat(),
        "reasoning_summary": f"Always predicts YES. Market: {context['market_question']}",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Simple YES Agent for ANVIANTA")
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
