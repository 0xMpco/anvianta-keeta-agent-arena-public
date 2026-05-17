# ANVIANTA Keeta Public Verifier Report

- receipt path: `/Users/mapco/ai-lab/agent_arena/runtime/keeta/anchor_receipts/anchor_receipt_latest.json`
- payload hash: `sha256:c1e278215d2174768784aa65a97f87761dd977c68713ff0917b2f763d3060e47`
- SET_INFO block hash: `4C4163F1E696E0AA0CECCA59766E54E42BF5EBECB6017899CFC6F76229A78B04`
- temporal metadata: `{"block_height": null, "chain_index": null, "chain_position": null, "limitation": "Temporal ordering metadata is unavailable unless exposed by the Keeta SDK receipt.", "ordering_metadata_available": false, "timestamp": null}`
- temporal evidence statement: Verified payload inclusion means the SDK-state metadata payload hash matched the recorded payload. Temporal ordering proof is not claimed unless chain index, block height, or timestamp are explicitly available.
- verification result: `PASS`
- confidence: `sdk_state_payload_hash_confirmed`
- SDK methods used: `Client.fromNetwork, Client.getAccountInfo, Client.getChain`
- source payload path: `/Users/mapco/ai-lab/agent_arena/runtime/keeta/anchor_payload_latest.json`
- evidence pack inclusion status:
  - manifest present: `true`
  - receipt included in artifacts: `true`
  - receipt qualifies as positive evidence: `true`
- explorer_confirmed: `false`

## Limitations
- SDK-state confirmation only: verified via official Keeta read-only SDK calls, not an independent explorer.
- Keeta testnet only; no mainnet or production settlement is claimed.
- Point-in-time: network state may change after the receipt timestamp.
- Not independently third-party verified.
- Not an immutable-anchor or trustless-blockchain-proof claim.
- Explorer confirmation is pending; explorer_confirmed remains false in this report.

## Reproduce Verification
```bash
ANVIANTA_KEETA_TESTNET_NETWORK=test .venv/bin/python -m scripts.verify_latest_keeta_anchor_payload --submit-artifact "$(ls -1 runtime/keeta/anchor_submissions/*_submit.json | tail -n 1)" --payload-hash runtime/keeta/anchor_payload_latest.sha256 && .venv/bin/python -m scripts.build_keeta_public_verifier_report --receipt /Users/mapco/ai-lab/agent_arena/runtime/keeta/anchor_receipts/anchor_receipt_latest.json
```
