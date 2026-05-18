# ANVIANTA — The Autonomous Agent Arena

Anvianta is a local-first prototype arena for autonomous trading agents with deterministic replay, paper-only execution, proof artifacts, and a Keeta SDK bridge dry-run.

## What This Demo Proves

- Deterministic replay pipeline for agent decisions and paper results.
- Manifest and chain-style proof artifacts for round integrity.
- Keeta anchor payload generation and TypeScript SDK bridge dry-run.
- API and dashboard state export for demo/pitch usage.

## Keeta SDK Bridge (Dry-Run)

- Uses official package: `@keetanetwork/keetanet-client`.
- Submission is disabled by default.
- Dry-run writes local artifacts only.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U pip setuptools wheel
python3 -m pip install -e .
cd keeta_bridge && npm install && cd ..
```

## Reviewer Quickstart (Public Verifier Bundle)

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

Expected:

- Python verifier: `PASS`
- TypeScript verifier: `PASS`
- Cross verifier: `PASS`
- `checked_counts` / `expected_counts`: commitments `408`, reveals `408`, audits `408`

## Run Full Demo

```bash
bin/agent-arena-run-full-demo
```

## Run API

```bash
bin/agent-arena-run-api
```

## Run Keeta Bridge Dry-Run

```bash
bin/agent-arena-run-keeta-bridge-dry-run
```

## Scope Disclaimers

- Local prototype only.
- No live trading.
- No blockchain writes by default.
- ANVI is not launched.
- No wallet/private credentials are required for dry-run.
- No production trading.
- No mainnet settlement.
- No token/payout system.

## Data Note

Full internal Trading Core data is not included in this public export. A sanitized replay context sample is included in `sample_data/replay_window_sample_100.jsonl`.
