# Keeta Proof Anchor Spec (Krok 12)

This document defines the local off-chain proof anchor format for Anvianta.

## What Gets Anchored

Anvianta anchors proof hashes, not raw trading data:

- `round_manifest_hash`
- latest manifest-chain hash and index
- chain validation status
- compact canonical anchor payload hash

## Why Hashes Only

- Preserve integrity and reproducibility of arena rounds.
- Avoid pushing private or sensitive trading data on-chain.
- Keep proof payload compact and deterministic.

No private keys, wallet data, or live account data are included.

## Current Scope (Local Spec)

- Build local anchor event artifact.
- `tx_status` is always `NOT_SUBMITTED`.
- No network call, no Keeta transaction write.

## Future Flow

1. Round manifest built locally
2. Anchor payload derived from manifest + manifest chain
3. Keeta transaction submitted by future adapter
4. Keeta tx hash stored back into Anvianta artifacts

## KTA / Keeta Role

- Keeta is the future proof settlement/anchoring network layer.
- KTA is treated as network/settlement asset context.

## ANVI Token Separation

- ANVI remains a separate future utility layer for arena economics.
- Krok 12 does not implement token launch logic.

