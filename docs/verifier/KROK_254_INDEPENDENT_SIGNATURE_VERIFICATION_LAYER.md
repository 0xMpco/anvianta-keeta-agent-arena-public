# KROK 254 — Independent Signature Verification Layer

## Summary

KROK 254 extends second-verifier coverage beyond structural bundle hashing to include
independent Ed25519 signed-decision verification via a TypeScript verifier.

---

## What Was Built

### TypeScript Signature Verifier

- **Source**: `keeta_bridge/src/second_signature_verifier.ts`
- **Entry point**: `dist/second_signature_verifier.js` (compiled)
- **npm script**: `verify-signatures-ts`
- **bin wrapper**: `bin/agent-arena-ts-verify-signatures`
- **Output**: `runtime/trust/signature_second_verifier_latest.json`

### Implementation

The verifier:
1. Reads `public_keys.json` from the bundle to build a `public_key_id → base64 key` map.
2. Reads all `reveals.jsonl` records.
3. For each reveal, checks for `ed25519_signature`, `signature`, or `sig` fields.
4. If a signature is found:
   - Looks up the public key by `public_key_id`.
   - Canonicalizes `decision_payload` via `JSON.stringify` with sorted keys.
   - Verifies the Ed25519 signature using Node.js built-in `createVerify("Ed25519")`.
   - Checks canonical payload hash against the commitment's `commit_payload_hash`.
5. If no signatures are found, outputs `WARN` with explicit limitation.

Uses Node.js built-in `crypto` only — no Python, no shell-out, no external signature library.

---

## Status Semantics

| Status | Meaning |
|---|---|
| **PASS** | Signed records found and all Ed25519 signatures verified |
| **WARN** | No signed records (legacy unsigned demo bundle); cannot verify authorship |
| **FAIL** | Signed records found but one or more signatures invalid |
| **NOT_APPLICABLE** | No signature fields found in any bundle record |

**WARN is not equivalent to PASS.** A WARN result means independent authorship
verification is not possible for the bundle.

---

## Current Status

The current demo bundle (`demo_round_v1`) contains **legacy unsigned records**.
All 408 records lack `ed25519_signature` fields.

Result: **WARN** — `signatures_checked: 0`, `unsigned_legacy_demo_count: 408`.

This is the correct and honest output. Independent authorship verification is NOT
possible for the current demo bundle.

---

## Failure Paths Tested

| Scenario | Expected |
|---|---|
| Valid signature | PASS |
| Tampered payload (canonicalization drift) | FAIL |
| Tampered signature | FAIL |
| Unknown `public_key_id` | FAIL |
| Missing `public_key_id` field | FAIL |
| Legacy unsigned record | WARN (not PASS) |
| No records at all | NOT_APPLICABLE |

---

## Reviewer Commands

```bash
# From public repo root (requires Node 18+)
cd keeta_bridge
npm ci
npm run verify-signatures-ts -- ../artifacts/public_verifier_bundle
cd ..

# Or via Python wrapper (from private repo)
python -m scripts.build_signature_second_verifier

# View saved report
cat runtime/trust/signature_second_verifier_latest.json | python -m json.tool
```

---

## Cross-Verifier Comparison

The Python verifier (`scripts/verify_public_bundle.py`) does not check Ed25519
signatures — it verifies structural integrity (counts, manifest hashes, audit
consistency).

The TypeScript signature verifier (`second_signature_verifier.ts`) checks Ed25519
signatures at the cryptographic level.

These are complementary: Python verifies structure, TypeScript verifies authorship
(where signatures are present).

---

## Limitations

1. **Demo bundle is unsigned** — WARN, not PASS.
2. **Public keys are operator-provided** — no independent key distribution or certificate authority.
3. **Canonicalization scope** — signatures are over `decision_payload` only (not the full reveal record).
4. **No independent federation** — a single operator runs both the arena and the verifier.
5. **Ed25519 raw key assumed** — 32-byte raw keys get DER-prefixed; other formats are skipped.

---

## Files

| File | Purpose |
|---|---|
| `keeta_bridge/src/second_signature_verifier.ts` | TypeScript verifier source |
| `keeta_bridge/dist/second_signature_verifier.js` | Compiled JS (gitignored) |
| `scripts/build_signature_second_verifier.py` | Python wrapper |
| `bin/agent-arena-ts-verify-signatures` | CLI entry point |
| `runtime/trust/signature_second_verifier_latest.json` | Latest output |
| `tests/test_second_signature_verifier.py` | Test suite |
