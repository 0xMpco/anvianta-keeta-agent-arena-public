from __future__ import annotations

from pathlib import Path

import pytest

from scripts.export_public_repo import export_public_repo, scan_export_folder


ROOT = Path(__file__).resolve().parents[1]


def test_public_export_creates_safe_repo(tmp_path: Path) -> None:
    target = tmp_path / "anvianta-keeta-agent-arena-public"
    result = export_public_repo(src_root=ROOT, target_path=target)
    assert result["status"] == "OK"

    assert (target / "README.md").exists()
    assert (target / "PUBLIC_EXPORT_MANIFEST.md").exists()
    assert (target / "keeta_bridge" / "package.json").exists()
    assert (target / "sample_data" / "replay_window_sample_100.jsonl").exists()
    assert (target / ".gitignore").exists()

    assert not any(target.rglob(".env"))
    assert not any(target.rglob("node_modules"))
    assert not any(target.rglob(".venv"))
    assert not any(target.rglob("trading_core.db"))


def test_export_scanner_catches_forbidden_patterns(tmp_path: Path) -> None:
    folder = tmp_path / "export"
    folder.mkdir(parents=True, exist_ok=True)
    bad = folder / "leak.md"
    bad.write_text("ANVIANTA_KEETA_SEED=not-allowed", encoding="utf-8")
    result = scan_export_folder(folder)
    assert any("ANVIANTA_KEETA_SEED" in row for row in result["findings"])


def test_export_scanner_catches_forbidden_path(tmp_path: Path) -> None:
    folder = tmp_path / "export"
    sub = folder / "node_modules"
    sub.mkdir(parents=True, exist_ok=True)
    (sub / "index.js").write_text("console.log('x')\n", encoding="utf-8")
    result = scan_export_folder(folder)
    assert any("Forbidden path segment" in row for row in result["findings"])


def test_export_scanner_catches_large_files(tmp_path: Path) -> None:
    folder = tmp_path / "export"
    folder.mkdir(parents=True, exist_ok=True)
    huge = folder / "big.log"
    huge.write_bytes(b"x" * (10 * 1024 * 1024 + 64))
    result = scan_export_folder(folder)
    assert any("File larger than 10MB" in row for row in result["findings"])
