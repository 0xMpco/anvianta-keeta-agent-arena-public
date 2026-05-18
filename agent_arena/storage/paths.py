from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_DIR = REPO_ROOT / "runtime"
COMMIT_REVEAL_DIR = RUNTIME_DIR / "commit_reveal"
COMMIT_REVEAL_AUDIT_DIR = COMMIT_REVEAL_DIR / "audit"
