# ANVIANTA Reviewer Quickstart Bundle v1

## Purpose
This quickstart is a minimal external reproducibility path for technical reviewers.

It helps a non-team reviewer run deterministic verifier tooling, reproduce PASS/WARN/FAIL outputs, and produce a bounded reproducibility statement without overclaiming decentralization, immutability, or production trading readiness.

## What A Reviewer Can Verify
- Internal consistency checks of supplied verifier artifacts.
- Tamper-evidence for included artifacts through hash checks.
- Holdout precommit consistency against holdout manifest.
- Key registry root publication consistency against registry and audit log snapshots.
- Public root hash mirror deterministic generation and output format.
- Release-profile trust gate output as currently implemented.

## What A Reviewer Cannot Verify
- Completeness of all upstream data.
- Immutable anchoring.
- Blockchain anchoring.
- Trustless operation.
- Decentralized verifier consensus.
- Production-grade trading safety or performance.

## Minimum Environment Requirements
- OS: macOS/Linux compatible shell
- Python: 3.12+
- Python dependencies from `pyproject.toml`:
  - `pydantic`
  - `fastapi`
  - `cryptography`
  - `httpx`
  - `uvicorn`
- No private keys required.
- No blockchain access required.

## Setup Commands
```bash
cd /Users/mapco/ai-lab/agent_arena
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U pip
python3 -m pip install -e .
```

If dependencies are missing, record `BLOCKED BY MISSING DEPS` in your reviewer output.

## Verification Commands
```bash
python3 -m scripts.verify_public_bundle artifacts/public_verifier_bundle
python3 -m scripts.verify_holdout_manifest_precommit
python3 -m scripts.verify_key_registry_root_publication
python3 -m scripts.build_public_root_hash_mirror
python3 -m scripts.validate_institutional_trust_gates --policy-profile release
python3 -m scripts.build_release_profile_trust_gate_summary
cat runtime/trust/release_profile_trust_gate_summary_latest.json
```

Optional Keeta receipt verification (only when a submit artifact exists and testnet read-only access is available):
```bash
ANVIANTA_KEETA_TESTNET_NETWORK=test bin/agent-arena-verify-keeta-anchor-receipt
.venv/bin/python -m scripts.build_keeta_public_verifier_report
cat runtime/keeta/keeta_public_verifier_report_latest.md
```

### Keeta Integration Proof Status

- Keeta **testnet**, SDK-state verified, payload-hash confirmed.
- SET_INFO block hash is recoverable from the receipt.
- Explorer confirmation is **pending** and is **not** claimed.
- The receipt is optional augmentation: a missing/non-PASS receipt does not
  affect the release gate. Allowed/forbidden public wording is fixed by
  `docs/keeta/KROK_226_KEETA_PUBLIC_CLAIM_POLICY.md` /
  `runtime/keeta/keeta_public_claim_policy_latest.json`.

### Keeta Receipt PASS Interpretation

- PASS means SDK-state payload-hash confirmation is present for testnet and the
  receipt includes a recoverable SET_INFO block hash.
- PASS does not mean explorer-confirmed, mainnet-ready, production settlement,
  immutable proof, or trustless proof.

## Expected Outputs
- `verify_public_bundle`: JSON with `status` (`PASS` or `FAIL`).
- `verify_holdout_manifest_precommit`: JSON with `status` (`PASS`/`WARN`/`FAIL`).
- `verify_key_registry_root_publication`: JSON with `status` (`PASS`/`FAIL`).
- `build_public_root_hash_mirror`: JSON with `status=OK` and `aggregate_root_hash`.
- `validate_institutional_trust_gates --policy-profile release`: JSON with `status` and per-check rows.
- `build_release_profile_trust_gate_summary`: writes `runtime/trust/release_profile_trust_gate_summary_latest.json`.
- `verify_latest_keeta_anchor_payload` (optional): writes a read-only receipt under `runtime/keeta/anchor_receipts/`.

## Troubleshooting
- `ModuleNotFoundError`: install dependencies and re-run.
- `FAIL` on hash mismatch: artifacts changed after generation; rebuild artifacts or use a consistent evidence pack.
- `WARN` from missing optional artifacts: note the limitation in reviewer statement.
- release-profile `FAIL`: inspect `failures` list from trust gate output.

## PASS/WARN/FAIL Interpretation
- PASS: verifier outputs reproduced; required checks passed.
- WARN: verifier ran but there are known gaps (for example missing optional artifacts).
- FAIL: verifier output indicates mismatch, malformed artifact, or failed trust gate check.

## Safe Wording For Reviewer Statement
Use wording like:

"I independently ran the provided ANVIANTA reviewer verification flow and reproduced the stated verifier outputs for the supplied artifacts."

Avoid wording that implies formal audit certification, trustless verification, decentralization, immutable proof, or production trading certification.
