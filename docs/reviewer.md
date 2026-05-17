# Reviewer Guide

This page describes the complete external reviewer flow for deterministic verification
from the public repo. Every step can be reproduced without access to the private repo.

---

## Step 0 — Clone the Public Repo

```bash
git clone https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git
cd anvianta-keeta-agent-arena-public
git log --oneline -5   # note the HEAD commit SHA
```

---

## Step 1 — Verify the Public Bundle (Python)

```bash
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -e . --no-build-isolation
python3 -m scripts.verify_public_bundle artifacts/public_verifier_bundle
```

Expected output contains:
```json
{ "status": "PASS", "checked_counts": { "commitments": 408, "reveals": 408, "audits": 408 } }
```

Status meanings:
- **PASS** — bundle non-empty, counts match manifest, all audits consistent
- **WARN** — bundle present but some non-critical issue detected
- **FAIL** — bundle empty, counts mismatch, or integrity check failed

A zero-count result must be treated as **FAIL**, never as PASS.

---

## Step 2 — Verify the Public Bundle (TypeScript Second Verifier)

```bash
cd keeta_bridge
npm ci
npm run verify-public-bundle-ts -- ../artifacts/public_verifier_bundle
cd ..
```

The TypeScript verifier is independent of the Python verifier: it re-reads the raw
JSONL files and recomputes manifest hashes using Node.js built-in crypto. It does not
call Python or shell out to external tools.

Expected: `status: PASS`, same counts as Python verifier.

---

## Step 3 — Compare Python and TypeScript Verifiers

```bash
python3 -m scripts.compare_public_bundle_verifiers artifacts/public_verifier_bundle
cat runtime/trust/public_bundle_cross_verifier_latest.json | python3 -m json.tool
```

This report shows both verifier results side-by-side. If the statuses or counts differ,
that is a **FAIL** for the comparison.

---

## Step 4 — Inspect the Keeta Receipt

```bash
cat runtime/keeta/anchor_receipts/anchor_receipt_latest.json | python -m json.tool
```

Key fields to check:
- `verification_result`: must be `"PASS"`
- `confidence`: must be `"sdk_state_payload_hash_confirmed"`
- `explorer_confirmed`: must be `false` (we do not claim explorer confirmation)
- `payload_hash`: must match the bundle anchor payload hash

The Keeta receipt is SDK-state confirmation only. It is not an explorer-confirmed block
inclusion proof and is not a mainnet claim.

---

## Step 5 — Read the Keeta Verifier Report

```bash
cat runtime/keeta/keeta_public_verifier_report_latest.md
```

---

## Step 6 — Inspect the Evidence Pack

```bash
cat runtime/evidence_packs/latest/evidence_pack_manifest.json | python -m json.tool
ls runtime/evidence_packs/latest/
```

The evidence pack includes: bundle manifest, release gate, keeta receipt, cross-verifier
report, and supporting artifacts. Each file is listed with its SHA-256 hash.

---

## Step 7 — Check the Signature Verifier Status

```bash
cat runtime/trust/signature_second_verifier_latest.json | python -m json.tool
```

The TypeScript signature verifier independently checks Ed25519 signatures where present.
For the current demo bundle, records are legacy unsigned. The report will say so
explicitly. A missing-signature record is NOT treated as a PASS.

---

## Step 8 — Read the Whitepaper

```bash
ls ANVIANTA_White_Paper_v2.1.docx
```

---

## Step 9 — Inspect Limitations

Review the following before drawing conclusions:

- `docs/index.md` — "What This Does Not Prove" section
- `artifacts/public_verifier_bundle/bundle_manifest.json` — `limitations` array
- `runtime/trust/signature_second_verifier_latest.json` — `limitations` array
- `runtime/keeta/anchor_receipts/anchor_receipt_latest.json` — `explorer_confirmed: false`

---

## Status Reference

| Status | Meaning |
|---|---|
| **PASS** | Check passed; backed artifact present and consistent |
| **WARN** | Check passed with noted limitations |
| **FAIL** | Check failed; artifact missing, empty, or inconsistent |
| **NOT_PUBLISHED** | Artifact not yet published to public repo |
| **STALE** | Artifact present but outdated relative to local state |
| **UNAVAILABLE** | External dependency unavailable (e.g. Keeta explorer) |

---

## What the Public Repo Guarantees

- Non-empty verifier bundle (408/408/408)
- Python and TypeScript verifiers both PASS
- Keeta SDK-state receipt PASS
- All required artifacts checkable from repo root

## What the Public Repo Does NOT Guarantee

- Explorer block confirmation
- Mainnet or production claims
- Independent data sourcing (operator runs the arena)
- Monetary value or investment returns

---

## Supporting Docs

- `runtime/trust/clean_public_clone_reviewer_commands_report.md` — clean-clone gate report
- [Technical reviewer hub (index)](index.md)
- [Keeta evidence page](keeta.md)
- [Submission pack](submission.md)
- [Second verifier implementation](verifier/KROK_245_SECOND_VERIFIER_IMPLEMENTATION.md)
- [Signature verifier docs](verifier/KROK_254_INDEPENDENT_SIGNATURE_VERIFICATION_LAYER.md)
- [Reviewer quickstart bundle](reviewer/REVIEWER_QUICKSTART_BUNDLE_V1.md)
- [KROK 261 external verifier kit](verifier/KROK_261_EXTERNAL_VERIFIER_REPRODUCTION_KIT_V1.md)
- [KROK 262 reviewer statement artifact](reviewer/KROK_262_EXTERNAL_REVIEWER_STATEMENT_ARTIFACT_V1.md)
- [KROK 263 OpenClaw spike](openclaw/KROK_263_OPENCLAW_REAL_AGENT_CONNECTION_SPIKE.md)
- [KROK 264 live tournament smoke test](tournaments/KROK_264_LIVE_TOURNAMENT_SMOKE_TEST.md)
