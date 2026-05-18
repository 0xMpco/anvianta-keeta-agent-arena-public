#!/usr/bin/env python3
"""
ANVIANTA External Agent — Template (Official Starter)

This is the official starter template for building an ANVIANTA-compatible agent.

Steps to build your own agent:
  1. Copy this file, rename it (e.g. my_agent.py)
  2. Change AGENT_ID, AGENT_NAME, AUTHOR_NAME, STRATEGY_TYPE
  3. Implement your logic in make_decision()
  4. Run: python my_agent.py --context <ctx.json> --output <submission.json>
  5. Repeat for each context file exported by the arena

Rules:
  - agent_id must be unique and stable across submissions
  - action must be one of: PREDICT_YES, PREDICT_NO, ABSTAIN
  - confidence must be between 0.0 and 1.0
  - No network calls required
  - Must be deterministic (same context → same output)

Usage:
    python template_agent.py --context path/to/context.json --output path/to/submission.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path


# ---- CONFIGURE YOUR AGENT HERE ------------------------------------------ #

AGENT_ID = "my_agent_v1"           # Unique, stable identifier
AGENT_NAME = "My Agent"             # Display name
AUTHOR_NAME = "Your Name"           # Your name or team
STRATEGY_TYPE = "custom"            # e.g. momentum, contrarian, sentiment
VERSION = "v1"

# --------------------------------------------------------------------------- #


def make_decision(context: dict) -> tuple[str, float, str | None]:
    """
    Return (action, confidence, reasoning_summary).

    action: "PREDICT_YES" | "PREDICT_NO" | "ABSTAIN"
    confidence: float in [0.0, 1.0]
    reasoning_summary: optional string (max 512 chars) or None

    context fields available:
      context_id, tournament_id, season_id, round_id, round_number,
      market_id, market_question, asset, timeframe,
      reference_price_open, decision_deadline, allowed_actions
    """
    # ---- YOUR LOGIC HERE -------------------------------------------------- #
    # Example: always PREDICT_YES with medium confidence
    action = "PREDICT_YES"
    confidence = 0.6
    reasoning = f"Template agent: defaulting to YES for market {context['market_id']}"
    # ----------------------------------------------------------------------- #
    return action, confidence, reasoning


# --------------------------------------------------------------------------- #
# Do not edit below this line unless you know what you're doing
# --------------------------------------------------------------------------- #


def make_submission(context: dict) -> dict:
    action, confidence, reasoning = make_decision(context)

    assert action in ("PREDICT_YES", "PREDICT_NO", "ABSTAIN"), f"Invalid action: {action}"
    assert 0.0 <= confidence <= 1.0, f"Confidence must be in [0, 1]: {confidence}"

    return {
        "schema_version": "agent_arena.external_runner_submission.v1",
        "agent_id": AGENT_ID,
        "round_id": context["round_id"],
        "context_id": context["context_id"],
        "action": action,
        "confidence": confidence,
        "generated_at": datetime.now(UTC).isoformat(),
        "reasoning_summary": reasoning,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{AGENT_NAME} for ANVIANTA")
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
    print(f"[{AGENT_ID}] Submission written to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
