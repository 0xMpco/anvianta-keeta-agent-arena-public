#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "runtime" / "reviewer" / "external_reviewer_statement_template_latest.json"
OUT_MD = ROOT / "runtime" / "reviewer" / "external_reviewer_statement_template_latest.md"


REQUIRED_WARNING = (
    "This template does not represent a completed third-party attestation unless signed "
    "by an actual external reviewer."
)


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_template() -> dict[str, Any]:
    return {
        "schema_version": "agent_arena.external_reviewer_statement_template.v1",
        "generated_at": _now(),
        "statement_status": "NOT_COMPLETED",
        "signed": False,
        "attestation_warning": REQUIRED_WARNING,
        "reviewer": {
            "name": "",
            "organization": "",
        },
        "review_scope": {
            "repo_commit_checked": "",
            "verifier_versions": {
                "python_public_bundle_verifier": "",
                "typescript_public_bundle_verifier": "",
                "signature_second_verifier": "",
            },
            "commands_executed": [],
            "bundle_counts": {
                "commitments": None,
                "reveals": None,
                "audits": None,
            },
            "result_hashes": [],
            "keeta_receipt_status": "NOT_REVIEWED",
            "explorer_confirmed": False,
        },
        "limitations_acknowledged": [
            "No decentralized or federated verification claim.",
            "No production trading readiness claim.",
            "No external attestation is implied unless an actual reviewer signs.",
        ],
        "optional_signature": {
            "reviewer_signature": "",
            "signature_algorithm": "",
            "signed_at": "",
        },
    }


def render_md(payload: dict[str, Any]) -> str:
    lines = [
        "# External Reviewer Statement Template (V1)",
        "",
        "> Template only. This file is unsigned and NOT_COMPLETED by default.",
        f"> {REQUIRED_WARNING}",
        "",
        f"- generated_at: `{payload['generated_at']}`",
        f"- statement_status: `{payload['statement_status']}`",
        f"- signed: `{str(payload['signed']).lower()}`",
        "",
        "## Reviewer Fields",
        "",
        "- reviewer.name: ``",
        "- reviewer.organization: ``",
        "- review_scope.repo_commit_checked: ``",
        "- review_scope.verifier_versions.*: ``",
        "- review_scope.commands_executed: `[]`",
        "- review_scope.bundle_counts: fill with observed counts",
        "- review_scope.result_hashes: fill with observed hashes",
        "- review_scope.keeta_receipt_status: `NOT_REVIEWED` by default",
        "- review_scope.explorer_confirmed: `false` unless independently verified",
        "",
        "## Required Honesty Guardrails",
        "",
    ]
    lines.extend([f"- {x}" for x in payload["limitations_acknowledged"]])
    lines += ["", "## Required Warning", "", REQUIRED_WARNING, ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build external reviewer statement template.")
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    args = parser.parse_args()

    payload = build_template()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    args.out_md.write_text(render_md(payload), encoding="utf-8")
    print(json.dumps({"status": "OK", "statement_status": payload["statement_status"], "signed": payload["signed"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
