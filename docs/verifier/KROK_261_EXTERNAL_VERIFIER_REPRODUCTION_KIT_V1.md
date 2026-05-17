# KROK 261 — External Verifier Reproduction Kit v1

This kit is a conservative reproducibility helper for independent technical reviewers.

## Scope

- Runs Python public bundle verifier.
- Runs TypeScript second verifier.
- Compares verifier parity.
- Runs signature verification layer.
- Verifies reviewer evidence pack integrity.
- Optionally checks Keeta receipt summary.
- Optionally checks public export integrity.
- Produces one unified reviewer report.

## Commands

```bash
bin/agent-arena-run-external-verifier-kit
```

Optional flags:

```bash
bin/agent-arena-run-external-verifier-kit --verify-keeta --include-public-export-integrity
```

## Outputs

- `runtime/reviewer/external_verifier_reproduction_latest.json`
- `runtime/reviewer/external_verifier_reproduction_report.md`

## PASS/WARN/FAIL Semantics

- `PASS`: all required verification layers passed and matched.
- `WARN`: verification completed but optional checks are missing/incomplete, or expected WARN states occurred.
- `FAIL`: required verification layers failed (bundle verification mismatch or integrity failure).

## Bundle Counts

Expected public demo bundle counts are available from:

- `artifacts/public_verifier_bundle/bundle_manifest.json`

## Keeta Limitation

- `explorer_confirmed` must remain `false` unless independently verified by an external source.
- SDK-state confirmation is not decentralized attestation.

## What This Proves

- Reproducibility of included verifier outputs.
- Internal consistency checks over exported artifacts.

## What This Does Not Prove

- Decentralized verification.
- Production trading readiness.
- Profitability/performance claims.
- Third-party attestation by itself.
