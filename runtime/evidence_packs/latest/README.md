# ANVIANTA Reviewer Evidence Pack v1

This pack supports external reproducibility of verifier outputs for included artifacts.

## What This Lets A Reviewer Verify
- Internal consistency checks for `408` commitments, `408` reveals, and `408` commit-reveal audits
- Tamper-evidence via per-file SHA-256 and aggregate pack hash
- Release-profile trust gate status from reproducible commands

## What This Does Not Prove
- Completeness of all possible source data
- Immutable anchoring or blockchain proof
- Decentralized or trustless verification
- Production-grade trading readiness

## Verification Flow
- `python3 -m scripts.verify_public_bundle artifacts/public_verifier_bundle`
- `python3 -m scripts.verify_holdout_manifest_precommit`
- `python3 -m scripts.verify_key_registry_root_publication`
- `python3 -m scripts.build_public_root_hash_mirror`
- `python3 -m scripts.validate_institutional_trust_gates --policy-profile release`
- `python3 -m scripts.build_release_profile_trust_gate_summary`

## PASS/WARN/FAIL Interpretation
- PASS: included files and checks match expected verifier outcomes
- WARN: verification ran but required context/artifacts are missing or incomplete
- FAIL: cryptographic hash mismatch, malformed artifact, or gate failure

## Aggregate Hash
- `sha256:a15a28a539d593a5d3ab9f9d42eadd2f4ae6377bf13c7b25c8e66f799a291e97`

## Keeta Anchor (Optional Augmentation)
- Keeta testnet receipt is included as optional evidence.
- SDK-state payload-hash confirmed; SET_INFO block hash recoverable.
- payload_hash: `sha256:c1e278215d2174768784aa65a97f87761dd977c68713ff0917b2f763d3060e47`
- set_info_block_hash: `4C4163F1E696E0AA0CECCA59766E54E42BF5EBECB6017899CFC6F76229A78B04`
- Explorer confirmation is NOT claimed (testnet, SDK-state only).
