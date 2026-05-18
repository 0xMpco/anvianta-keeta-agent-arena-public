from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = ROOT / "keeta_bridge"
KEETA_RUNTIME_DIR = ROOT / "runtime" / "keeta"
DRY_RUN_JSON_PATH = KEETA_RUNTIME_DIR / "keeta_bridge_dry_run_v1.json"
DRY_RUN_REPORT_PATH = KEETA_RUNTIME_DIR / "keeta_bridge_dry_run_report.md"
INTROSPECTION_JSON_PATH = KEETA_RUNTIME_DIR / "keeta_sdk_introspection_v1.json"
INTROSPECTION_REPORT_PATH = KEETA_RUNTIME_DIR / "keeta_sdk_introspection_report.md"
TESTNET_SUBMIT_JSON_PATH = KEETA_RUNTIME_DIR / "keeta_testnet_submit_result_v1.json"
TESTNET_SUBMIT_REPORT_PATH = KEETA_RUNTIME_DIR / "keeta_testnet_submit_report.md"
TESTNET_RECOVER_JSON_PATH = KEETA_RUNTIME_DIR / "keeta_testnet_recover_result_v1.json"
TESTNET_RECOVER_REPORT_PATH = KEETA_RUNTIME_DIR / "keeta_testnet_recover_report.md"
DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS = 120.0


def _require(path: Path, label: str) -> None:
    if not path.exists():
        raise RuntimeError(f"Keeta bridge missing {label}: {path}")


def _assert_bridge_ready(bridge_dir: Path) -> None:
    _require(bridge_dir, "bridge folder")
    _require(bridge_dir / "package.json", "package.json")
    _require(bridge_dir / "src", "src folder")
    if not (bridge_dir / "node_modules").exists():
        raise RuntimeError(
            f"Keeta bridge dependencies are not installed: {bridge_dir / 'node_modules'}. "
            f"Run `cd {bridge_dir} && npm install` first."
        )
    if shutil.which("npm") is None:
        raise RuntimeError("npm is not available in PATH. Install Node.js and npm to run the Keeta SDK bridge.")


def _run_npm_script(
    bridge_dir: Path,
    script: str,
    timeout_seconds: float | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        done = subprocess.run(
            ["npm", "run", script],
            cwd=str(bridge_dir),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        limit = f"{timeout_seconds:.1f}" if timeout_seconds is not None else "unknown"
        raise TimeoutError(f"Keeta bridge {script} timed out after {limit}s") from exc
    if done.returncode != 0:
        message = done.stderr.strip() or done.stdout.strip() or "Unknown npm error"
        raise RuntimeError(f"Keeta bridge {script} failed: {message}")
    return done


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


def validate_keeta_sdk_introspection_artifact(payload: dict[str, Any]) -> dict[str, Any]:
    required = {
        "schema_version",
        "status",
        "sdk_package",
        "sdk_version",
        "top_level_keys",
        "user_client_prototype_keys",
        "supports_send_transaction_pattern",
        "supports_metadata_set_info",
        "supports_generic_anchor_method",
    }
    missing = sorted(required - set(payload.keys()))
    if missing:
        raise RuntimeError(f"Invalid keeta SDK introspection artifact. Missing keys: {', '.join(missing)}")
    if payload.get("sdk_package") != "@keetanetwork/keetanet-client":
        raise RuntimeError("Invalid keeta SDK introspection artifact: unexpected sdk_package value.")
    return payload


def validate_keeta_testnet_submit_artifact(payload: dict[str, Any]) -> dict[str, Any]:
    required = {
        "schema_version",
        "status",
        "submit_status",
        "network",
        "mode",
        "signer_public_key",
        "anchor_payload_hash",
        "round_manifest_hash",
        "notes",
        "raw_response_sanitized",
    }
    missing = sorted(required - set(payload.keys()))
    if missing:
        raise RuntimeError(f"Invalid keeta testnet submit artifact. Missing keys: {', '.join(missing)}")
    serialized = json.dumps(payload).lower()
    if "anvianta_keeta_seed" in serialized or "private_key" in serialized or "wallet seed" in serialized:
        raise RuntimeError("Unsafe keeta testnet submit artifact: seed/private key marker detected.")
    return payload


def validate_keeta_testnet_recover_artifact(payload: dict[str, Any]) -> dict[str, Any]:
    required = {
        "schema_version",
        "status",
        "recover_status",
        "network",
        "signer_public_key",
        "tx_hash",
        "notes",
        "raw_response_sanitized",
    }
    missing = sorted(required - set(payload.keys()))
    if missing:
        raise RuntimeError(f"Invalid keeta testnet recover artifact. Missing keys: {', '.join(missing)}")
    serialized = json.dumps(payload).lower()
    if "anvianta_keeta_seed" in serialized or "private_key" in serialized or "wallet seed" in serialized:
        raise RuntimeError("Unsafe keeta testnet recover artifact: seed/private key marker detected.")
    return payload


def run_keeta_bridge_dry_run(*, bridge_dir: Path = BRIDGE_DIR, runtime_dir: Path = KEETA_RUNTIME_DIR) -> dict[str, Any]:
    _assert_bridge_ready(bridge_dir)
    _require(bridge_dir / "src" / "dry_run.ts", "src/dry_run.ts")
    done = _run_npm_script(bridge_dir, "dry-run")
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


def run_keeta_sdk_introspection(*, bridge_dir: Path = BRIDGE_DIR, runtime_dir: Path = KEETA_RUNTIME_DIR) -> dict[str, Any]:
    _assert_bridge_ready(bridge_dir)
    _require(bridge_dir / "src" / "introspect_sdk.ts", "src/introspect_sdk.ts")
    done = _run_npm_script(bridge_dir, "introspect")
    out_json = runtime_dir / "keeta_sdk_introspection_v1.json"
    out_md = runtime_dir / "keeta_sdk_introspection_report.md"
    _require(out_json, "introspection JSON output")
    _require(out_md, "introspection report output")
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    validate_keeta_sdk_introspection_artifact(payload)
    return {
        "status": "OK",
        "output_json": str(out_json),
        "output_md": str(out_md),
        "sdk_version": payload.get("sdk_version"),
        "supports_generic_anchor_method": payload.get("supports_generic_anchor_method"),
        "generic_anchor_method_selected": payload.get("generic_anchor_method_selected"),
        "npm_stdout": done.stdout.strip(),
    }


def run_keeta_testnet_submit(
    *,
    bridge_dir: Path = BRIDGE_DIR,
    runtime_dir: Path = KEETA_RUNTIME_DIR,
    timeout_seconds: float = DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    if os.environ.get("ANVIANTA_KEETA_ENABLE_SUBMIT") != "true":
        raise RuntimeError("Refusing Keeta testnet submit: ANVIANTA_KEETA_ENABLE_SUBMIT must be true.")
    if not os.environ.get("ANVIANTA_KEETA_SEED"):
        raise RuntimeError("Refusing Keeta testnet submit: ANVIANTA_KEETA_SEED must be set.")
    if os.environ.get("ANVIANTA_KEETA_NETWORK") != "test":
        raise RuntimeError("Refusing Keeta testnet submit: ANVIANTA_KEETA_NETWORK must be test.")
    _assert_bridge_ready(bridge_dir)
    _require(bridge_dir / "src" / "submit_anchor.ts", "src/submit_anchor.ts")

    done = _run_npm_script(bridge_dir, "submit:testnet", timeout_seconds=timeout_seconds)
    out_json = runtime_dir / "keeta_testnet_submit_result_v1.json"
    out_md = runtime_dir / "keeta_testnet_submit_report.md"
    _require(out_json, "testnet submit JSON output")
    _require(out_md, "testnet submit report output")
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    validate_keeta_testnet_submit_artifact(payload)
    return {
        "status": "OK",
        "output_json": str(out_json),
        "output_md": str(out_md),
        "submit_status": payload.get("submit_status"),
        "tx_hash": payload.get("tx_hash"),
        "mode": payload.get("mode"),
        "anchor_payload_hash": payload.get("anchor_payload_hash"),
        "npm_stdout": done.stdout.strip(),
    }


def run_keeta_testnet_recover(
    *,
    bridge_dir: Path = BRIDGE_DIR,
    runtime_dir: Path = KEETA_RUNTIME_DIR,
    timeout_seconds: float = DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    if os.environ.get("ANVIANTA_KEETA_ENABLE_SUBMIT") != "true":
        raise RuntimeError("Refusing Keeta testnet recover: ANVIANTA_KEETA_ENABLE_SUBMIT must be true.")
    if not os.environ.get("ANVIANTA_KEETA_SEED"):
        raise RuntimeError("Refusing Keeta testnet recover: ANVIANTA_KEETA_SEED must be set.")
    if os.environ.get("ANVIANTA_KEETA_NETWORK") != "test":
        raise RuntimeError("Refusing Keeta testnet recover: ANVIANTA_KEETA_NETWORK must be test.")
    _assert_bridge_ready(bridge_dir)
    _require(bridge_dir / "src" / "recover_vote_staple.ts", "src/recover_vote_staple.ts")

    done = _run_npm_script(bridge_dir, "recover:testnet", timeout_seconds=timeout_seconds)
    out_json = runtime_dir / "keeta_testnet_recover_result_v1.json"
    out_md = runtime_dir / "keeta_testnet_recover_report.md"
    _require(out_json, "testnet recover JSON output")
    _require(out_md, "testnet recover report output")
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    validate_keeta_testnet_recover_artifact(payload)
    return {
        "status": "OK",
        "output_json": str(out_json),
        "output_md": str(out_md),
        "recover_status": payload.get("recover_status"),
        "tx_hash": payload.get("tx_hash"),
        "npm_stdout": done.stdout.strip(),
    }
