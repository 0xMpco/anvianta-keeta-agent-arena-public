# Reviewer Quickstart Bundle v1

## Scope
This quickstart is the public reproducibility path from a clean clone. It verifies bundle integrity and conservative evidence claims only.

## Requirements
- Python 3.12+
- Node 18+

## Canonical Commands
```bash
git clone https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git
cd anvianta-keeta-agent-arena-public

python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U pip setuptools wheel
python3 -m pip install -e .

python3 scripts/verify_public_bundle.py
node scripts/verify_public_bundle.mjs
python3 scripts/compare_public_bundle_verifiers.py
```

## Expected Statuses
- Python verifier: `PASS`
- TypeScript verifier: `PASS`
- Cross-verifier report: `PASS`
- `checked_counts` / `expected_counts`: commitments `408`, reveals `408`, audits `408`

## Troubleshooting
- `setuptools.build_meta`: rerun `python3 -m pip install -U pip setuptools wheel` then `python3 -m pip install -e .`
- Missing `cryptography`: rerun `python3 -m pip install -e .`
- Missing `node`: run Python verifier and mark TS verifier not run
- Any verifier `FAIL`: treat as real failure and report exact output
- Zero-count output is always `FAIL`

## Clean-Clone Gate Artifact
- `runtime/trust/clean_public_clone_reviewer_commands_latest.json`
- `runtime/trust/clean_public_clone_reviewer_commands_report.md`

## Explicit Non-Claims
- No explorer confirmation claim.
- No mainnet or production settlement claim.
- No trustless or decentralized verification claim.
- No investment performance claim.
