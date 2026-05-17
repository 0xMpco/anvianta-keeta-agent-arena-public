# External Verifier Quickstart v1

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e . --no-build-isolation
cd keeta_bridge && npm ci && cd ..
```

## Run

```bash
bin/agent-arena-run-external-verifier-kit --verify-keeta
```

## Inspect Outputs

```bash
cat runtime/reviewer/external_verifier_reproduction_latest.json
cat runtime/reviewer/external_verifier_reproduction_report.md
```

## Expected Conservative States

- Python verifier: `PASS`
- TypeScript verifier: `PASS`
- Verifier parity: `PASS`
- Signature layer: `WARN` or `PASS` depending on signature availability
- Evidence pack integrity: `PASS` or `WARN`
- Keeta check: optional, conservative, `explorer_confirmed=false`

## Notes
- Python commands in this quickstart require Python 3.12+.
- Signature verifier `WARN` is expected when the demo bundle is legacy unsigned.
