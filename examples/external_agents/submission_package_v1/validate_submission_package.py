#!/usr/bin/env python3
"""
Standalone validator for the v1 external agent submission package.

Usage:
    python3 validate_submission_package.py \
        --manifest agent_manifest.example.json \
        --submission submission.example.json

Exits 0 if valid, 1 otherwise. Prints a JSON validation report.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as a standalone script from anywhere in the repo
_THIS = Path(__file__).resolve()
_REPO_ROOT = _THIS.parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from agent_arena.submission_package.validator import validate_submission_package


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an external agent submission package.")
    parser.add_argument("--manifest", required=True, help="Path to agent_manifest.json")
    parser.add_argument("--submission", required=True, help="Path to submission.json")
    args = parser.parse_args()

    result = validate_submission_package(Path(args.manifest), Path(args.submission))
    payload = result.model_dump(mode="json")
    print(json.dumps(payload, indent=2))
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
