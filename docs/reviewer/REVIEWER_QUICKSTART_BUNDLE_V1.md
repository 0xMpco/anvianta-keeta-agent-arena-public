# Reviewer Quickstart Bundle v1

## Scope
This quickstart is the public reproducibility path from a clean clone. It verifies bundle integrity and conservative evidence claims only.

## Requirements
- Python 3.12+
- Node 18+

## Commands
```bash
git clone https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git
cd anvianta-keeta-agent-arena-public

python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e . --no-build-isolation

python3 -m scripts.verify_public_bundle artifacts/public_verifier_bundle
cd keeta_bridge && npm ci && npm run verify-public-bundle-ts -- ../artifacts/public_verifier_bundle && cd ..
python3 -m scripts.compare_public_bundle_verifiers artifacts/public_verifier_bundle
python3 -m scripts.build_signature_second_verifier
python3 -m scripts.run_external_verifier_reproduction_kit --bundle-dir artifacts/public_verifier_bundle
```

## Expected Statuses
- Python verifier: `PASS`
- TypeScript verifier: `PASS`
- Cross-verifier report: `PASS`
- Signature verifier: `PASS` or `WARN` (legacy unsigned demo records)
- External verifier kit: `PASS` or `WARN`

## Clean-Clone Gate Artifact
- `runtime/trust/clean_public_clone_reviewer_commands_latest.json`
- `runtime/trust/clean_public_clone_reviewer_commands_report.md`

## Explicit Non-Claims
- No explorer confirmation claim.
- No mainnet or production settlement claim.
- No trustless or decentralized verification claim.
- No investment performance claim.
