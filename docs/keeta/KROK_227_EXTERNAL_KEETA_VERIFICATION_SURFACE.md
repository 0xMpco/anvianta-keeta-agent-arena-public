# KROK 227 — External Keeta Verification Surface

This step adds a reviewer-facing verification surface for the existing Keeta
receipt evidence.

It does not submit to Keeta, does not call recover, and does not claim
explorer confirmation.

## Reviewer Command

Use the one-command wrapper:

```bash
bin/agent-arena-verify-keeta-anchor-receipt
```

This executes:

```bash
.venv/bin/python -m scripts.verify_latest_keeta_anchor_payload
```

## Public Verifier Report

Build the report:

```bash
.venv/bin/python -m scripts.build_keeta_public_verifier_report
```

Outputs:

- `runtime/keeta/keeta_public_verifier_report_latest.json`
- `runtime/keeta/keeta_public_verifier_report_latest.md`

The report includes:

- receipt path
- payload hash
- SET_INFO block hash
- verification result
- confidence
- SDK methods used
- source payload path
- evidence pack inclusion status
- `explorer_confirmed=false`
- limitations
- exact reproduction command

## Claim Boundary

PASS means SDK-state payload-hash confirmation is present for the Keeta
testnet anchor payload and a recoverable SET_INFO block hash is available in
the receipt.

PASS does not mean explorer-confirmed, mainnet-ready, production settlement,
or immutable/trustless proof.
