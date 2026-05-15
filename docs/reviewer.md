# Reviewer Guide

This page collects the external reviewer flow for deterministic verification.

## Primary Reviewer Artifact
- [Reviewer quickstart bundle](reviewer/REVIEWER_QUICKSTART_BUNDLE_V1.md)

## Required Verification Commands
```bash
.venv/bin/python -m scripts.verify_reviewer_evidence_pack
.venv/bin/python -m scripts.validate_institutional_trust_gates --policy-profile release
```

## Optional Keeta Verification Commands
```bash
ANVIANTA_KEETA_TESTNET_NETWORK=test bin/agent-arena-verify-keeta-anchor-receipt
.venv/bin/python -m scripts.build_keeta_public_verifier_report
```

## Supporting Submission Material
- [Hackathon submission readiness pack](submission/KROK_228_HACKATHON_SUBMISSION_READINESS_PACK.md)
- [Runtime submission summary](../runtime/submission/hackathon_submission_summary_latest.md)
