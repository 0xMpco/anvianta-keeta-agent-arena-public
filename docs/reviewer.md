# Reviewer Quickstart

Run the public verifier bundle locally and confirm reproducible evidence.

## Main Links

- [White Paper v2.2](https://github.com/0xMpco/anvianta-keeta-agent-arena-public/blob/main/ANVIANTA_White_Paper_v2.2.pdf)
- [Public Repo](https://github.com/0xMpco/anvianta-keeta-agent-arena-public)
- [Reviewer Quickstart](reviewer.md)
- [Download PDF](https://github.com/0xMpco/anvianta-keeta-agent-arena-public/raw/main/ANVIANTA_White_Paper_v2.2.pdf)

## Canonical Command Sequence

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

## Step 0 — Requirements

- macOS/Linux shell
- Python 3
- Node.js
- Git

## Step 1 — Clone the public repo

```bash
git clone https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git
cd anvianta-keeta-agent-arena-public
```

## Step 2 — Create isolated Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## Step 3 — Install local verifier package

```bash
python3 -m pip install -U pip setuptools wheel
python3 -m pip install -e .
```

## Step 4 — Run Python verifier

```bash
python3 scripts/verify_public_bundle.py
```

Expected output:

- status: `PASS`
- commitments/reveals/audits: `408/408/408`
- `checked_counts` matches `expected_counts`

## Step 5 — Run TypeScript verifier

```bash
node scripts/verify_public_bundle.mjs
```

Expected output:

- status: `PASS`
- commitments/reveals/audits: `408/408/408`

## Step 6 — Compare Python and TypeScript outputs

```bash
python3 scripts/compare_public_bundle_verifiers.py
```

Expected output:

- status: `PASS`

## Troubleshooting

- If `setuptools.build_meta` error appears, run `python3 -m pip install -U pip setuptools wheel` and rerun `python3 -m pip install -e .`.
- If `cryptography` is missing, install did not complete; rerun `python3 -m pip install -e .`.
- If `node` command is missing, install Node.js or run Python verifier only and mark TS verifier not run.
- If any verifier returns `FAIL`, treat it as a real failure and report exact output.
- Zero-count result must be `FAIL`, never `PASS`.

## Status Meaning

- `PASS` = bundle non-empty and verifier checks passed
- `WARN` = verifier found a non-critical limitation or scope warning
- `FAIL` = integrity/count/import/check failure
- `NETWORK_UNAVAILABLE` = online clone/network issue, not proof corruption

## Honest Scope

- Public repo supports reviewer/verifier flow today.
- External-agent local competition currently runs in private/dev repo.
- Hosted public external-agent onboarding is future work.
- No production trading.
- No mainnet settlement.
- No token/payout system.
