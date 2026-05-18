"""ANVIANTA Keeta public claim policy (KROK 226).

Defines the *exact* wording ANVIANTA is allowed to use publicly about its
Keeta testnet anchor, and the wording that is forbidden. The policy is
generated against the live receipt so the allowed claim never asserts more
than the receipt actually supports.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agent_arena.proof.keeta_receipt_evidence import (
    KEETA_RECEIPT_LIMITATIONS,
    summarize_keeta_receipt,
)

POLICY_SCHEMA = "anvianta.keeta_public_claim_policy.v1"

ALLOWED_CLAIMS = [
    "ANVIANTA has SDK-state payload-hash confirmation on Keeta testnet for its proof-bundle anchor payload.",
    "The receipt includes a recoverable SET_INFO block hash.",
    "The Keeta receipt is included as optional evidence in the reviewer evidence pack.",
]

FORBIDDEN_CLAIMS = [
    "explorer-confirmed",
    "independently explorer-verified",
    "mainnet-ready",
    "production settlement",
    "immutable proof",
    "trustless blockchain proof",
    "investment performance verification",
]

# Substrings that must never appear in the rendered allowed claim text.
_FORBIDDEN_SUBSTRINGS = [
    "explorer-confirmed",
    "explorer confirmed",
    "explorer-verified",
    "explorer verified",
    "mainnet",
    "production settlement",
    "immutable",
    "trustless",
    "investment performance",
]


def build_public_claim_policy(*, receipt_path: Path) -> dict[str, Any]:
    """Build the policy artifact bound to the current receipt state."""
    receipt = summarize_keeta_receipt(receipt_path)
    qualifies = bool(receipt.get("qualifies_as_positive_evidence"))

    if qualifies:
        approved_public_statement = (
            "ANVIANTA has SDK-state payload-hash confirmation on Keeta testnet "
            "for its proof-bundle anchor payload "
            f"(payload_hash {receipt.get('payload_hash')}); the receipt includes "
            f"a recoverable SET_INFO block hash "
            f"({receipt.get('set_info_block_hash')}) and is included as optional "
            "evidence in the reviewer evidence pack. Explorer confirmation is "
            "pending and is not claimed."
        )
    else:
        approved_public_statement = (
            "No qualifying Keeta testnet receipt is currently available; ANVIANTA "
            "makes no SDK-state payload-hash confirmation claim until a PASS "
            "receipt with a recoverable SET_INFO block hash exists. Explorer "
            "confirmation is not claimed."
        )

    # Defense-in-depth: the rendered statement must not contain forbidden wording.
    lowered = approved_public_statement.lower()
    leaked = [s for s in _FORBIDDEN_SUBSTRINGS if s in lowered]
    # "pending and is not claimed" legitimately mentions explorer; ensure we
    # only flag *positive* forbidden assertions, not negations.
    leaked = [
        s
        for s in leaked
        if s not in {"explorer-confirmed", "explorer confirmed", "explorer-verified", "explorer verified"}
    ]
    if leaked:
        raise ValueError(
            f"approved public statement contains forbidden wording: {leaked}"
        )

    return {
        "schema_version": POLICY_SCHEMA,
        "project": "ANVIANTA",
        "environment": "keeta_testnet",
        "receipt_path": str(receipt_path),
        "receipt_qualifies_as_positive_evidence": qualifies,
        "receipt_verification_result": receipt.get("verification_result"),
        "receipt_confidence": receipt.get("confidence"),
        "payload_hash": receipt.get("payload_hash"),
        "set_info_block_hash": receipt.get("set_info_block_hash"),
        "explorer_confirmed": receipt.get("explorer_confirmed"),
        "allowed_claims": list(ALLOWED_CLAIMS),
        "forbidden_claims": list(FORBIDDEN_CLAIMS),
        "approved_public_statement": approved_public_statement,
        "limitations": list(KEETA_RECEIPT_LIMITATIONS),
        "remaining_external_dependency": (
            "Independent explorer / external REST or RPC endpoint confirmation "
            "(non-SDK) for the SET_INFO block / metadata, or successful external "
            "endpoint discovery, is still pending."
        ),
    }
