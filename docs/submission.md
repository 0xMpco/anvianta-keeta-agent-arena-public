# Submission Pack

This page links the current hackathon/reviewer submission package and states
the canonical safe claim for each published artifact.

---

## Published Submission Artifacts

| Artifact | Status | Path |
|---|---|---|
| Release trust gate | **PASS** | `runtime/trust/release_profile_trust_gate_summary_latest.json` |
| Evidence pack manifest | **PASS** | `runtime/evidence_packs/latest/evidence_pack_manifest.json` |
| Public verifier bundle | **PASS** (408/408/408) | `artifacts/public_verifier_bundle/` |
| Python verifier | **PASS** | re-runnable from public repo |
| TypeScript second verifier | **PASS** | re-runnable from public repo |
| Keeta receipt | **PASS** (SDK-state) | `runtime/keeta/anchor_receipts/anchor_receipt_latest.json` |
| Public export integrity | **PASS** (post-KROK-253) | `runtime/trust/public_export_integrity_latest.json` |
| Reproducibility freeze | **PASS** (post-KROK-255) | `runtime/submission/public_reviewer_reproducibility_freeze_latest.json` |
| Clean public clone command gate | **PASS** (when generated) | `runtime/trust/clean_public_clone_reviewer_commands_latest.json` |
| Explorer confirmation | **NOT_PUBLISHED** | pending |

---

## Core Submission Docs

- [KROK 228 Hackathon Submission Readiness Pack](submission/KROK_228_HACKATHON_SUBMISSION_READINESS_PACK.md)
- [KROK 250 Final Hackathon Submission Freeze](submission/KROK_250_FINAL_HACKATHON_SUBMISSION_FREEZE.md)
- [Runtime submission summary](../runtime/submission/hackathon_submission_summary_latest.md)
- [Public reviewer reproducibility freeze](../runtime/submission/public_reviewer_reproducibility_freeze_latest.json)

---

## Canonical Safe Claim

ANVIANTA is a proof-of-performance arena for AI agents with:
- release trust gate **PASS**
- reviewer evidence pack **PASS**
- non-empty public verifier bundle **408/408/408**
- Python verifier **PASS**
- TypeScript second verifier **PASS**
- Keeta testnet SDK-state payload-hash confirmation **PASS**

Explorer confirmation remains pending and is not claimed.
Python verifier claims require Python 3.12+ environment.

---

## Non-Claims

- Explorer confirmation pending — not claimed, not implied.
- No mainnet claim.
- No production-grade settlement claim.
- No independent network-verification claim.
- No investment-return or token-sale claim.
- No trustless or decentralized verification claim.
- No future profitability claim.
- Ed25519 independent signature verification is WARN — demo bundle uses legacy unsigned records.

---

## Freeze Policy (Active since KROK 250)

After KROK 255 freeze:
- **Allowed**: bugfixes, broken-link fixes, deployment fixes, copy corrections
- **Disallowed**: new major features, unvalidated claims, any new PASS badge without backing artifact
