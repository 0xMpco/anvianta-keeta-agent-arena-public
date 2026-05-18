"""Reusable, conservative validator for the optional Keeta anchor receipt.

The Keeta testnet receipt is *optional augmentation* for ANVIANTA reviewer /
release evidence. This module decides whether a receipt may be presented as
**positive** evidence, without ever upgrading the claim beyond SDK-state.

Hard rules for a receipt to qualify as positive evidence:

  - the receipt file exists and parses
  - ``verification_result == "PASS"``
  - ``confidence == "sdk_state_payload_hash_confirmed"``
  - ``payload_hash`` is present and non-empty
  - ``set_info_block_hash`` is present and non-empty
  - ``explorer_confirmed`` is exactly ``False`` (we never claim explorer-confirmed;
    a receipt asserting ``true`` here is treated as untrusted, not stronger)

Anything else (missing / WARN / FAIL / malformed / explorer_confirmed truthy)
is reported with ``qualifies_as_positive_evidence = False`` and explicit
reasons. Callers must keep the receipt optional: a missing or non-qualifying
receipt must never break unrelated release artifacts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

KEETA_RECEIPT_SCHEMA = "anvianta.keeta_anchor_receipt.v1"
REQUIRED_VERIFICATION_RESULT = "PASS"
REQUIRED_CONFIDENCE = "sdk_state_payload_hash_confirmed"

KEETA_RECEIPT_LIMITATIONS = [
    "SDK-state confirmation only: verified via official Keeta read-only SDK calls, not an independent explorer.",
    "Keeta testnet only; no mainnet or production settlement is claimed.",
    "Point-in-time: network state may change after the receipt timestamp.",
    "Not independently third-party verified.",
    "Not an immutable-anchor or trustless-blockchain-proof claim.",
]


def summarize_keeta_receipt(receipt_path: Path) -> dict[str, Any]:
    """Return a structured, conservative summary of the Keeta receipt.

    Never raises for a missing/bad receipt — the receipt is optional.
    """
    summary: dict[str, Any] = {
        "schema": "anvianta.keeta_receipt_evidence_summary.v1",
        "receipt_path": str(receipt_path),
        "present": False,
        "parsed": False,
        "qualifies_as_positive_evidence": False,
        "schema_version": None,
        "verification_result": None,
        "confidence": None,
        "payload_hash": None,
        "set_info_block_hash": None,
        "temporal_metadata": {
            "chain_index": None,
            "block_height": None,
            "timestamp": None,
            "chain_position": None,
            "ordering_metadata_available": False,
            "limitation": "Temporal ordering metadata is unavailable unless exposed by the Keeta SDK receipt.",
        },
        "temporal_evidence_statement": "Payload inclusion is distinct from temporal ordering proof.",
        "explorer_confirmed": None,
        "limitations": list(KEETA_RECEIPT_LIMITATIONS),
        "reasons": [],
    }

    if not receipt_path.exists() or not receipt_path.is_file():
        summary["reasons"].append("receipt not present (optional augmentation absent)")
        return summary
    summary["present"] = True

    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        summary["reasons"].append(f"receipt unreadable/malformed: {exc}")
        return summary
    if not isinstance(receipt, dict):
        summary["reasons"].append("receipt is not a JSON object")
        return summary
    summary["parsed"] = True

    schema_version = receipt.get("schema_version")
    verification_result = receipt.get("verification_result")
    confidence = receipt.get("confidence")
    payload_hash = receipt.get("payload_hash")
    set_info_block_hash = receipt.get("set_info_block_hash")
    temporal_metadata = receipt.get("temporal_metadata")
    explorer_confirmed = receipt.get("explorer_confirmed")

    summary["schema_version"] = schema_version
    summary["verification_result"] = verification_result
    summary["confidence"] = confidence
    summary["payload_hash"] = payload_hash if isinstance(payload_hash, str) else None
    summary["set_info_block_hash"] = (
        set_info_block_hash if isinstance(set_info_block_hash, str) else None
    )
    if isinstance(temporal_metadata, dict):
        summary["temporal_metadata"] = {
            "chain_index": temporal_metadata.get("chain_index"),
            "block_height": temporal_metadata.get("block_height"),
            "timestamp": temporal_metadata.get("timestamp"),
            "chain_position": temporal_metadata.get("chain_position"),
            "ordering_metadata_available": bool(temporal_metadata.get("ordering_metadata_available") is True),
            "limitation": temporal_metadata.get("limitation")
            or "Temporal metadata copied from receipt when available; not an independent ordering proof.",
        }
    summary["explorer_confirmed"] = explorer_confirmed

    reasons: list[str] = []
    if schema_version != KEETA_RECEIPT_SCHEMA:
        reasons.append(
            f"schema_version is {schema_version!r}, expected {KEETA_RECEIPT_SCHEMA!r}"
        )
    if verification_result != REQUIRED_VERIFICATION_RESULT:
        reasons.append(
            f"verification_result is {verification_result!r}, expected "
            f"{REQUIRED_VERIFICATION_RESULT!r}"
        )
    if confidence != REQUIRED_CONFIDENCE:
        reasons.append(
            f"confidence is {confidence!r}, expected {REQUIRED_CONFIDENCE!r}"
        )
    if not (isinstance(payload_hash, str) and payload_hash.strip()):
        reasons.append("payload_hash missing or empty")
    if not (isinstance(set_info_block_hash, str) and set_info_block_hash.strip()):
        reasons.append("set_info_block_hash missing or empty")
    if explorer_confirmed is not False:
        # Must be exactly False. We never present an explorer-confirmed claim;
        # a receipt asserting true is treated as untrusted, not stronger.
        reasons.append(
            f"explorer_confirmed is {explorer_confirmed!r}, expected False"
        )

    summary["reasons"] = reasons
    summary["qualifies_as_positive_evidence"] = len(reasons) == 0
    if summary["qualifies_as_positive_evidence"]:
        summary["reasons"] = [
            "PASS receipt with SDK-state payload-hash confirmation and a "
            "recoverable SET_INFO block hash; explorer confirmation not claimed."
        ]
    return summary
