from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = ROOT / "keeta_bridge"
KEETA_RUNTIME_DIR = ROOT / "runtime" / "keeta"
DRY_RUN_JSON_PATH = KEETA_RUNTIME_DIR / "keeta_bridge_dry_run_v1.json"
DRY_RUN_REPORT_PATH = KEETA_RUNTIME_DIR / "keeta_bridge_dry_run_report.md"


def _require(path: Path, label: str) -> None:
    if not path.exists():
        raise RuntimeError(f"Keeta bridge missing {label}: {path}")


def validate_keeta_bridge_dry_run_artifact(payload: dict[str, Any]) -> dict[str, Any]:
    required = {
        "schema_version",
        "status",
        "dry_run_status",
        "submit_status",
        "network",
        "environment",
        "bridge_payload",
        "bridge_payload_hash",
    }
    missing = sorted(required - set(payload.keys()))
    if missing:
        raise RuntimeError(f"Invalid keeta bridge dry-run artifact. Missing keys: {', '.join(missing)}")
    bridge_required = {"project", "proof_type", "payload_hash", "round_manifest_hash", "created_at"}
    bridge = payload.get("bridge_payload")
    if not isinstance(bridge, dict):
        raise RuntimeError("Invalid keeta bridge dry-run artifact: bridge_payload must be an object.")
    bridge_missing = sorted(bridge_required - set(bridge.keys()))
    if bridge_missing:
        raise RuntimeError(f"Invalid bridge payload. Missing keys: {', '.join(bridge_missing)}")
    return payload


def run_keeta_bridge_dry_run(*, bridge_dir: Path = BRIDGE_DIR, runtime_dir: Path = KEETA_RUNTIME_DIR) -> dict[str, Any]:
    _require(bridge_dir, "bridge folder")
    _require(bridge_dir / "package.json", "package.json")
    _require(bridge_dir / "src", "src folder")
    _require(bridge_dir / "src" / "dry_run.ts", "src/dry_run.ts")
    if not (bridge_dir / "node_modules").exists():
        raise RuntimeError(
            f"Keeta bridge dependencies are not installed: {bridge_dir / 'node_modules'}. "
            f"Run `cd {bridge_dir} && npm install` first."
        )
    if shutil.which("npm") is None:
        raise RuntimeError("npm is not available in PATH. Install Node.js and npm to run the Keeta SDK bridge.")

    done = subprocess.run(
        ["npm", "run", "dry-run"],
        cwd=str(bridge_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        message = done.stderr.strip() or done.stdout.strip() or "Unknown npm error"
        raise RuntimeError(f"Keeta bridge dry-run failed: {message}")

    out_json = runtime_dir / "keeta_bridge_dry_run_v1.json"
    out_md = runtime_dir / "keeta_bridge_dry_run_report.md"
    _require(out_json, "dry-run JSON output")
    _require(out_md, "dry-run report output")
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    validate_keeta_bridge_dry_run_artifact(payload)
    return {
        "status": "OK",
        "output_json": str(out_json),
        "output_md": str(out_md),
        "dry_run_status": payload.get("dry_run_status"),
        "submit_status": payload.get("submit_status"),
        "bridge_payload_hash": payload.get("bridge_payload_hash"),
        "npm_stdout": done.stdout.strip(),
    }
