# External Verifier Quickstart v1

Use this exact sequence for external reviewer reproduction.

## Commands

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

## Expected

- Python verifier: `PASS`
- TypeScript verifier: `PASS`
- Cross verifier: `PASS`
- `checked_counts` / `expected_counts`:
  - commitments = `408`
  - reveals = `408`
  - audits = `408`

## Troubleshooting

- If `setuptools.build_meta` appears, rerun:
  - `python3 -m pip install -U pip setuptools wheel`
  - `python3 -m pip install -e .`
- If `cryptography` is missing, install did not complete; rerun `python3 -m pip install -e .`.
- If `node` is missing, run Python verifier and mark TS verifier not run.
- Any verifier `FAIL` must be treated as a real verification failure.
- Zero-count output is always `FAIL`.
