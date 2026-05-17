# Keeta Verification (Conservative Scope)

ANVIANTA Keeta evidence in this release is **testnet SDK-state confirmation only**.
No stronger claim is made or implied.

---

## Keeta Receipt Status

| Field | Value |
|---|---|
| verification_result | **PASS** |
| confidence | `sdk_state_payload_hash_confirmed` |
| explorer_confirmed | **false** |
| network | testnet |
| payload_hash | `sha256:c1e278215d2174768784aa65a97f87761dd977c68713ff0917b2f763d3060e47` |
| SET_INFO block hash | `4C4163F1E696E0AA0CECCA59766E54E42BF5EBECB6017899CFC6F76229A78B04` |

---

## Published Artifacts

- `runtime/keeta/anchor_receipts/anchor_receipt_latest.json` — receipt
- `runtime/keeta/keeta_public_verifier_report_latest.json` — verifier report (JSON)
- `runtime/keeta/keeta_public_verifier_report_latest.md` — verifier report (Markdown)

All three files must be present in the public repo. If any is missing, treat
Keeta receipt status as **NOT_PUBLISHED**, not PASS.

---

## Reviewer Commands

```bash
# From public repo root
cat runtime/keeta/anchor_receipts/anchor_receipt_latest.json | python -m json.tool
cat runtime/keeta/keeta_public_verifier_report_latest.md
```

From the private repo (requires Keeta SDK environment):
```bash
ANVIANTA_KEETA_TESTNET_NETWORK=test bin/agent-arena-verify-keeta-anchor-receipt
```

---

## Claim Boundary

**Allowed claim:**
SDK-state payload-hash confirmation on Keeta testnet. The receipt includes a recoverable
SET_INFO block hash matching the anchor payload hash, verified via official Keeta
read-only SDK calls (`Client.fromNetwork`, `Client.getAccountInfo`, `Client.getChain`).

**Not claimed:**
- Explorer-confirmed block finality
- Mainnet deployment
- Production settlement
- Trustless or decentralized verification
- Investment performance verification
- Temporal ordering proof (SDK timestamp/height/index metadata unavailable in current receipt)

---

## Keeta References

- [KROK 227 external Keeta verification surface](keeta/KROK_227_EXTERNAL_KEETA_VERIFICATION_SURFACE.md)
- [Keeta public verifier report](../runtime/keeta/keeta_public_verifier_report_latest.md)
- [Keeta public claim policy](../runtime/keeta/keeta_public_claim_policy_latest.json)
