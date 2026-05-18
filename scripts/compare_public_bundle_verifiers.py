#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.verifier.public_bundle import verify_bundle as verify_bundle_py

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / "artifacts" / "public_verifier_bundle"
DEFAULT_OUT = ROOT / "runtime" / "trust" / "public_bundle_cross_verifier_latest.json"


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _ts_verify(bundle_dir: Path) -> dict[str, Any]:
    dist_verifier = ROOT / "keeta_bridge" / "dist" / "second_public_bundle_verifier.js"
    if dist_verifier.exists():
        done = subprocess.run(
            ["node", str(dist_verifier), str(bundle_dir)],
            capture_output=True,
            text=True,
            check=False,
            timeout=180,
        )
        stdout = (done.stdout or "").strip().splitlines()
        if done.returncode in {0, 1} and stdout:
            try:
                return json.loads(stdout[-1])
            except json.JSONDecodeError:
                pass
    cmd = [
        "npm",
        "--prefix",
        str(ROOT / "keeta_bridge"),
        "run",
        "verify-public-bundle-ts",
        "--silent",
        "--",
        str(bundle_dir),
    ]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=180)
    if done.returncode not in {0, 1}:
        return {
            "status": "FAIL",
            "checked_counts": {"commitments": 0, "reveals": 0, "audits": 0},
            "failures": [
                {
                    "reason": "ts_verifier_execution_failed",
                    "returncode": done.returncode,
                    "stderr_tail": (done.stderr or "")[-2000:],
                    "stdout_tail": (done.stdout or "")[-2000:],
                }
            ],
        }
    stdout = (done.stdout or "").strip().splitlines()
    if not stdout:
        return {
            "status": "FAIL",
            "checked_counts": {"commitments": 0, "reveals": 0, "audits": 0},
            "failures": [{"reason": "ts_verifier_no_output"}],
        }
    try:
        payload = json.loads(stdout[-1])
    except json.JSONDecodeError as exc:
        return {
            "status": "FAIL",
            "checked_counts": {"commitments": 0, "reveals": 0, "audits": 0},
            "failures": [{"reason": "ts_verifier_non_json_output", "error": str(exc)}],
        }
    return payload


def build_comparison(bundle_dir: Path) -> dict[str, Any]:
    py = verify_bundle_py(bundle_dir)
    ts = _ts_verify(bundle_dir)
    py_counts = py.get("checked_counts", {})
    ts_counts = ts.get("checked_counts", {})
    mismatches: list[dict[str, Any]] = []
    if py.get("status") != ts.get("status"):
        mismatches.append({"field": "status", "python": py.get("status"), "typescript": ts.get("status")})
    for field in ("commitments", "reveals", "audits"):
        if py_counts.get(field) != ts_counts.get(field):
            mismatches.append(
                {
                    "field": f"checked_counts.{field}",
                    "python": py_counts.get(field),
                    "typescript": ts_counts.get(field),
                }
            )
    return {
        "schema_version": "agent_arena.public_bundle_cross_verifier.v1",
        "generated_at": _now(),
        "bundle_dir": str(bundle_dir),
        "status": "PASS" if not mismatches and py.get("status") == "PASS" and ts.get("status") == "PASS" else "FAIL",
        "python_verifier": py,
        "typescript_verifier": ts,
        "mismatches": mismatches,
        "checked_counts": {
            "python": py_counts,
            "typescript": ts_counts,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare Python and TypeScript public bundle verifiers.")
    parser.add_argument("bundle_dir", type=Path, nargs="?", default=DEFAULT_BUNDLE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    report = build_comparison(args.bundle_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "output_json": str(args.out)}, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
