#!/usr/bin/env python3
"""
End-to-end local demo for the v1 submission package.

Steps:
  1. Validate the example package
  2. Export tournament contexts via the arena
  3. Promote the example submission to the first exported context
  4. Import + score deterministically
  5. Print leaderboard hash

No network. No wallet. No real trading.
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

_THIS = Path(__file__).resolve()
_REPO_ROOT = _THIS.parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from agent_arena.contracts.external_runner_v1 import ExternalAgentProfile
from agent_arena.external_runner.context_exporter import export_contexts
from agent_arena.external_runner.runner_importer import import_submissions
from agent_arena.submission_package.validator import validate_submission_package


PKG_DIR = _THIS.parent
MANIFEST_PATH = PKG_DIR / "agent_manifest.example.json"
SUBMISSION_PATH = PKG_DIR / "submission.example.json"


def _runner_submission_from_package(manifest: dict, submission: dict, target_context: dict) -> dict:
    return {
        "schema_version": "agent_arena.external_runner_submission.v1",
        "agent_id": manifest["agent_id"],
        "round_id": target_context["round_id"],
        "context_id": target_context["context_id"],
        "action": submission["action"],
        "confidence": submission["confidence"],
        "generated_at": datetime.now(UTC).isoformat(),
        "reasoning_summary": submission.get("reasoning_summary"),
    }


def run_demo() -> dict:
    print("[1/5] Validating example submission package...")
    result = validate_submission_package(MANIFEST_PATH, SUBMISSION_PATH)
    if not result.valid:
        print(json.dumps({"status": "INVALID_PACKAGE", "errors": result.errors}, indent=2))
        return {"status": "INVALID_PACKAGE", "errors": result.errors}
    print(f"  ✓ valid (agent_id={result.agent_id})")

    print("[2/5] Exporting tournament contexts...")
    export_result = export_contexts()
    contexts_dir = Path(export_result["paths"]["contexts_dir"])
    first_ctx_path = sorted(contexts_dir.glob("*.json"))[0]
    target_context = json.loads(first_ctx_path.read_text())
    print(f"  ✓ {export_result['manifest']['context_count']} contexts (target: {target_context['context_id']})")

    print("[3/5] Promoting example submission to current context...")
    manifest = json.loads(MANIFEST_PATH.read_text())
    submission = json.loads(SUBMISSION_PATH.read_text())
    runner_submission = _runner_submission_from_package(manifest, submission, target_context)

    submissions_dir = _REPO_ROOT / "artifacts" / "external_runner" / "submissions"
    submissions_dir.mkdir(parents=True, exist_ok=True)
    out_path = submissions_dir / f"{manifest['agent_id']}__{target_context['context_id']}.json"
    out_path.write_text(json.dumps(runner_submission, indent=2))
    print(f"  ✓ wrote {out_path.name}")

    print("[4/5] Importing + scoring...")
    profile = ExternalAgentProfile(
        agent_id=manifest["agent_id"],
        agent_name=manifest["agent_name"],
        author_name=manifest["author_name"],
        strategy_type=manifest["strategy_type"],
        version=manifest["version"],
        description=manifest["description"],
        registered_at=datetime.now(UTC),
    )
    import_result = import_submissions(agent_profiles=[profile])
    print(
        f"  ✓ imported {import_result['import_result']['valid_count']} valid, "
        f"{import_result['import_result']['rejected_count']} rejected"
    )

    leaderboard_hash = import_result["tournament_results"]["leaderboard_hash"]
    print(f"[5/5] Leaderboard hash: {leaderboard_hash}")

    return {
        "status": "OK",
        "agent_id": manifest["agent_id"],
        "context_id": target_context["context_id"],
        "leaderboard_hash": leaderboard_hash,
        "valid_count": import_result["import_result"]["valid_count"],
    }


if __name__ == "__main__":
    payload = run_demo()
    print(json.dumps({"status": payload["status"], "leaderboard_hash": payload.get("leaderboard_hash")}, indent=2))
    raise SystemExit(0 if payload["status"] == "OK" else 1)
