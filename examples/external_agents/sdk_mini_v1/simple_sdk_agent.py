#!/usr/bin/env python3
"""Simple SDK Mini example — runs from the repo root.

Usage:
    python3 examples/external_agents/sdk_mini_v1/simple_sdk_agent.py

No HTTP, no auth, no wallet. Reads context from local artifacts, writes
a submission package to examples/external_agents/sdk_mini_v1/output/.
"""

from __future__ import annotations

from pathlib import Path

from agent_arena.external_agent_sdk import ArenaClient

REPO_ROOT = Path(__file__).resolve().parents[3]
CONTEXTS_DIR = REPO_ROOT / "artifacts" / "external_runner" / "contexts"
OUT_DIR = Path(__file__).parent / "output"


def decide(context) -> tuple[str, float, str]:
    """Trivial strategy: always predict YES at 0.65 confidence."""
    return (
        "PREDICT_YES",
        0.65,
        f"Simple baseline: predicting price up for {context.asset} at "
        f"reference {context.reference_price_open}.",
    )


def main() -> None:
    client = ArenaClient()

    manifest = client.build_agent_manifest(
        agent_id="sdk_mini_example_agent_v1",
        agent_name="SDK Mini Example",
        author_name="ANVIANTA Demo",
        strategy_type="baseline_yes",
        version="1.0.0",
        description="Always-yes baseline agent built with the SDK Mini.",
        github="https://github.com/example/sdk-mini-agent",
    )

    context_ids = client.list_context_ids(CONTEXTS_DIR)
    print(f"Available contexts: {len(context_ids)}")

    context = client.load_context(CONTEXTS_DIR)
    print(f"Loaded context: {context.context_id} | {context.asset} | {context.market_question}")

    action, confidence, reasoning = decide(context)

    submission = client.build_submission(
        context,
        action=action,
        confidence=confidence,
        agent_id=manifest.agent_id,
        reasoning_summary=reasoning,
    )

    result = client.validate_submission_package(manifest, submission)
    if not result.valid:
        print(f"Validation FAILED: {result.errors}")
        return

    written = client.save_submission_package(submission, out_dir=OUT_DIR, manifest=manifest)
    print(f"Submission written: {written['submission']}")
    print(f"Manifest written:   {written['manifest']}")
    print(f"Action: {submission.action}  Confidence: {submission.confidence}")
    print("Validation: PASS")


if __name__ == "__main__":
    main()
