# PUBLIC EXPORT MANIFEST — KROK 253

- generated_at: `2026-05-17T15:40:22Z`
- private_repo_head_sha: `777907bb410d6c53dc37d7c97bdf3b3252f4b78f`
- bundle_hash: `sha256:2f88ca0e56dea63628172d4967f37e11d32188471d1abf9c2ea378798f59ce0e`
- keeta_payload_hash: `sha256:c1e278215d2174768784aa65a97f87761dd977c68713ff0917b2f763d3060e47`
- export_integrity_status: PASS (post-KROK-253)
- second_verifier_status: PASS (TypeScript)
- keeta_receipt_status: PASS (SDK-state, testnet, explorer_confirmed=false)
- freeze_status: KROK 255 (reproducibility freeze)

---

## Bundle Counts

- commitments: 408
- reveals: 408
- audits: 408
- public_keys: 10
- round_id: demo_round_v1

---

## Included Folders & Artifacts

### Core Python Package
- `agent_arena/` — arena kernel, verifiers, keeta bridge, identity, SDK

### Verification
- `artifacts/public_verifier_bundle/` — 408/408/408 commit-reveal-audit records
- `scripts/verify_public_bundle.py` — Python verifier (re-runnable)
- `keeta_bridge/src/second_public_bundle_verifier.ts` — TypeScript second verifier

### Runtime Reports
- `runtime/trust/public_bundle_cross_verifier_latest.json` — Python/TS comparison
- `runtime/trust/release_profile_trust_gate_summary_latest.json` — release gate
- `runtime/keeta/anchor_receipts/anchor_receipt_latest.json` — Keeta receipt
- `runtime/keeta/keeta_public_verifier_report_latest.json` — Keeta verifier report
- `runtime/keeta/keeta_public_verifier_report_latest.md` — Keeta verifier report (MD)
- `runtime/evidence_packs/latest/` — reviewer evidence pack

### Docs
- `docs/index.md` — technical reviewer hub
- `docs/reviewer.md` — reviewer step-by-step guide
- `docs/keeta.md` — Keeta evidence scope
- `docs/submission.md` — submission pack
- `docs/verifier/KROK_245_SECOND_VERIFIER_IMPLEMENTATION.md`
- `docs/demo/KROK_248_END_TO_END_PUBLIC_DEMO_V1.md`
- `docs/builders/KROK_249_EXTERNAL_AGENT_ONBOARDING_V1.md`
- `docs/builders/AGENT_DECISION_FORMAT_V1.md`
- `docs/builders/SIGNED_DECISION_QUICKSTART_V1.md`

### Scripts & Bin
- `scripts/` — 17 verifier/validation scripts
- `bin/` — executable wrappers
- `bin/agent-arena-validate-public-export-integrity` — KROK 251 integrity gate

### Other
- `examples/` — example agent implementations
- `tests/` — 49 test files
- `sample_data/` — sanitized replay window sample
- `keeta_bridge/` — TypeScript SDK bridge

---

## Exact Reviewer Commands

```bash
# Clone
git clone https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git
cd anvianta-keeta-agent-arena-public

# Python verifier
python -m venv .venv && source .venv/bin/activate && pip install -e .
python -m scripts.verify_public_bundle artifacts/public_verifier_bundle

# TypeScript second verifier
cd keeta_bridge && npm ci && npm run verify-public-bundle-ts -- ../artifacts/public_verifier_bundle && cd ..

# Cross-verifier report
cat runtime/trust/public_bundle_cross_verifier_latest.json | python -m json.tool

# Keeta receipt
cat runtime/keeta/anchor_receipts/anchor_receipt_latest.json | python -m json.tool

# Evidence pack
cat runtime/evidence_packs/latest/evidence_pack_manifest.json | python -m json.tool

# Public export integrity self-check
python -m scripts.validate_public_export_integrity
```

---

## Excluded Sensitive Categories

- Secrets and credential files
- Wallet credentials and seed materials
- Exchange authentication paths and live execution hooks
- Internal planning/transcript memory artifacts
- Large raw datasets and database files
- External repository dependencies and environment directories (node_modules, .venv, __pycache__)
- Private runtime state (holdout, checkpoints, identity keys, keeta_testnet submit logs)

---

## Disclaimers

- Local prototype only; no live trading.
- No blockchain writes by default.
- ANVI token not launched.
- explorer_confirmed: false — not claimed, not implied.
- Keeta confidence: SDK-state payload-hash confirmed; not explorer-confirmed.
- Reward semantics: DEMO_POINTS_ONLY — no monetary value.
