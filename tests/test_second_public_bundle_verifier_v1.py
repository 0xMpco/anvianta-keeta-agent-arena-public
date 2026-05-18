from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.compare_public_bundle_verifiers import build_comparison

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "artifacts" / "public_verifier_bundle"


def _run_ts(bundle: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "npm",
            "--prefix",
            str(ROOT / "keeta_bridge"),
            "run",
            "verify-public-bundle-ts",
            "--silent",
            "--",
            str(bundle),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )


def _last_json(stdout: str) -> dict:
    lines = [line for line in stdout.strip().splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else {}


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm not available")
def test_ts_verifier_passes_current_bundle() -> None:
    done = _run_ts(BUNDLE)
    assert done.returncode == 0
    payload = _last_json(done.stdout)
    assert payload["status"] == "PASS"
    assert payload["checked_counts"]["commitments"] > 0


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm not available")
def test_ts_verifier_fails_empty_bundle(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "bundle_manifest.json").write_text(json.dumps({"schema_version": "x"}), encoding="utf-8")
    for name in ("commitments.jsonl", "reveals.jsonl", "commit_reveal_audits.jsonl"):
        (bundle / name).write_text("", encoding="utf-8")
    (bundle / "public_keys.json").write_text(json.dumps({"keys": []}), encoding="utf-8")
    done = _run_ts(bundle)
    assert done.returncode != 0


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm not available")
def test_cross_verifier_agreement() -> None:
    report = build_comparison(BUNDLE)
    assert report["status"] == "PASS"
    assert report["mismatches"] == []
