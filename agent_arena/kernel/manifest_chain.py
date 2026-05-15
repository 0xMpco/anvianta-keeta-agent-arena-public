from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.storage.jsonl_store import append_jsonl, read_jsonl

CHAIN_SCHEMA_VERSION = "agent_arena.manifest_chain_entry.v1"


def _utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_manifest_chain(path: Path) -> list[dict[str, Any]]:
    rows = read_jsonl(path)
    entries: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        entries.append(row)
    return entries


def latest_manifest_hash(path: Path) -> str | None:
    entries = load_manifest_chain(path)
    if not entries:
        return None
    latest = str(entries[-1].get("round_manifest_hash") or "").strip()
    return latest or None


def append_manifest_chain_entry(
    *,
    path: Path,
    round_id: str,
    round_manifest_path: Path,
    round_manifest_hash: str,
    previous_round_manifest_hash: str | None,
    appended_at: str | None = None,
) -> dict[str, Any]:
    entries = load_manifest_chain(path)
    entry: dict[str, Any] = {
        "schema_version": CHAIN_SCHEMA_VERSION,
        "chain_index": len(entries),
        "round_id": round_id,
        "round_manifest_path": str(round_manifest_path),
        "round_manifest_hash": round_manifest_hash,
        "previous_round_manifest_hash": previous_round_manifest_hash,
        "appended_at": appended_at or _utc_now_iso(),
    }
    append_jsonl(path, entry)
    return entry


def validate_manifest_chain_entries(entries: list[dict[str, Any]]) -> dict[str, Any]:
    errors: list[str] = []
    seen_hashes: set[str] = set()
    latest_hash: str | None = None

    for i, entry in enumerate(entries):
        expected_index = i
        actual_index = entry.get("chain_index")
        if actual_index != expected_index:
            errors.append(
                f"chain_index gap at row {i}: expected {expected_index}, got {actual_index}"
            )

        entry_hash = str(entry.get("round_manifest_hash") or "").strip()
        if not entry_hash:
            errors.append(f"missing round_manifest_hash at chain_index {actual_index}")
        elif entry_hash in seen_hashes:
            errors.append(f"duplicate round_manifest_hash detected: {entry_hash}")
        else:
            seen_hashes.add(entry_hash)
            latest_hash = entry_hash

        prev_hash = entry.get("previous_round_manifest_hash")
        expected_prev = None if i == 0 else entries[i - 1].get("round_manifest_hash")
        if prev_hash != expected_prev:
            errors.append(
                f"broken previous hash link at chain_index {actual_index}: "
                f"expected {expected_prev!r}, got {prev_hash!r}"
            )

        manifest_path = Path(str(entry.get("round_manifest_path") or ""))
        if not manifest_path.exists():
            errors.append(
                f"missing manifest file at chain_index {actual_index}: {manifest_path}"
            )

    status = "PASS" if not errors else "FAIL"
    return {
        "schema_version": "agent_arena.manifest_chain.validation.v1",
        "status": status,
        "entry_count": len(entries),
        "latest_round_manifest_hash": latest_hash,
        "errors": errors,
    }


def validate_manifest_chain(path: Path) -> dict[str, Any]:
    entries = load_manifest_chain(path)
    result = validate_manifest_chain_entries(entries)
    result["chain_path"] = str(path)
    return result


def render_manifest_chain_validation_report(payload: dict[str, Any]) -> str:
    errors = payload.get("errors") or []
    lines = [
        "# Manifest Chain Validation Report",
        "",
        f"- Status: `{payload.get('status')}`",
        f"- Chain path: `{payload.get('chain_path')}`",
        f"- Entry count: `{payload.get('entry_count')}`",
        f"- Latest manifest hash: `{payload.get('latest_round_manifest_hash')}`",
        "",
    ]
    if not errors:
        lines.append("- Validation checks passed.")
    else:
        lines.append("## Errors")
        lines.append("")
        for err in errors:
            lines.append(f"- {err}")
    lines.append("")
    lines.append("- Local hash-chain validation only. No blockchain anchoring is performed.")
    return "\n".join(lines) + "\n"
