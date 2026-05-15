# ANVIANTA Keeta Public Verifier Report

- receipt path: `runtime/keeta/anchor_receipts/anchor_receipt_latest.json`
- payload hash: `sha256:c1e278215d2174768784aa65a97f87761dd977c68713ff0917b2f763d3060e47`
- SET_INFO block hash: `4C4163F1E696E0AA0CECCA59766E54E42BF5EBECB6017899CFC6F76229A78B04`
- verification result: `PASS`
- confidence: `sdk_state_payload_hash_confirmed`
- explorer_confirmed: `false`

## Reproduce Verification

```bash
ANVIANTA_KEETA_TESTNET_NETWORK=test bin/agent-arena-verify-keeta-anchor-receipt
.venv/bin/python -m scripts.build_keeta_public_verifier_report
```

## Limitations
- SDK-state confirmation only: verified via official Keeta read-only SDK calls, not an independent explorer.
- Keeta testnet only; no mainnet or production settlement is claimed.
- Point-in-time: network state may change after the receipt timestamp.
- Not independently third-party verified.
- Not an immutable-anchor or trustless-blockchain-proof claim.
- Explorer confirmation is pending and is not claimed.
