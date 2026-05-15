from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing artifact: {path}")
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def canonical_json_hash(obj: Any) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def build_manifest_hash(manifest_without_hash: dict[str, Any]) -> str:
    payload = dict(manifest_without_hash)
    payload.pop("generated_at", None)
    payload.pop("round_manifest_hash", None)
    return canonical_json_hash(payload)

