#!/usr/bin/env python3
"""KROK 254 — Run TypeScript signature verifier and save output.

Calls the TypeScript second_signature_verifier via npm, captures JSON output,
and writes it to runtime/trust/signature_second_verifier_latest.json.

Status semantics (from the TS verifier):
  PASS          — signed records found and all verified
  WARN          — no signed records (legacy unsigned demo bundle)
  FAIL          — signed records found but one or more invalid
  NOT_APPLICABLE — no signature fields at all
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_DIR = ROOT / "artifacts" / "public_verifier_bundle"
KEETA_BRIDGE = ROOT / "keeta_bridge"
OUTPUT = ROOT / "runtime" / "trust" / "signature_second_verifier_latest.json"


def run_ts_signature_verifier(bundle_dir: Path = BUNDLE_DIR) -> dict:
    cmd = [
        "npm",
        "--prefix", str(KEETA_BRIDGE),
        "run", "verify-signatures-ts",
        "--silent", "--",
        str(bundle_dir),
    ]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=180)
    if done.returncode not in {0, 1}:
        return {
            "schema_version": "agent_arena.signature_second_verifier.v1",
            "status": "FAIL",
            "signatures_checked": 0,
            "failures": [
                {
                    "reason": "ts_verifier_execution_failed",
                    "returncode": done.returncode,
                    "stderr_tail": (done.stderr or "")[-2000:],
                }
            ],
            "warnings": [],
            "limitations": [],
        }
    stdout = (done.stdout or "").strip().splitlines()
    if not stdout:
        return {
            "schema_version": "agent_arena.signature_second_verifier.v1",
            "status": "FAIL",
            "signatures_checked": 0,
            "failures": [{"reason": "ts_verifier_no_output"}],
            "warnings": [],
            "limitations": [],
        }
    try:
        return json.loads(stdout[-1])
    except json.JSONDecodeError:
        # Try parsing full stdout
        try:
            return json.loads("\n".join(stdout))
        except json.JSONDecodeError:
            return {
                "schema_version": "agent_arena.signature_second_verifier.v1",
                "status": "FAIL",
                "signatures_checked": 0,
                "failures": [{"reason": "ts_verifier_json_parse_error", "stdout_tail": "\n".join(stdout[-20:])}],
                "warnings": [],
                "limitations": [],
            }


def main() -> int:
    result = run_ts_signature_verifier()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    status = result.get("status", "UNKNOWN")
    print(json.dumps(result, indent=2))
    # PASS and WARN are both acceptable exits (WARN = unsigned demo bundle)
    return 0 if status in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    sys.exit(main())
