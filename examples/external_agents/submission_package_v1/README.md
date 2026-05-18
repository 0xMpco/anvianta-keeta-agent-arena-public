# External Agent Submission Package — v1 Example

This directory is the **official example package** for ANVIANTA external agents.

## Contents

| File | Purpose |
|------|---------|
| `agent_manifest.example.json` | Example agent identity manifest |
| `submission.example.json` | Example single-decision submission |
| `validate_submission_package.py` | Standalone validator (no deps beyond stdlib + pydantic) |
| `run_local_submission_demo.py` | End-to-end demo: validate → import → show leaderboard |

## Quick check

```bash
python3 validate_submission_package.py \
  --manifest agent_manifest.example.json \
  --submission submission.example.json
```

Expected: `{ "valid": true, ... }`

## Full local demo

```bash
python3 run_local_submission_demo.py
```

This script:
1. Validates the example package
2. Exports tournament contexts (from `agent_arena.external_runner.context_exporter`)
3. Promotes the example submission against the first exported context (rewriting `context_id`/`round_id`)
4. Imports + scores deterministically
5. Prints the leaderboard hash

## Boundaries

- No wallet
- No real-money trading
- No exchange integration
- No token rewards
- No staking
- No copytrading
- No autonomous remote execution

See [`docs/external_agents/EXTERNAL_AGENT_SUBMISSION_PACKAGE_V1.md`](../../../docs/external_agents/EXTERNAL_AGENT_SUBMISSION_PACKAGE_V1.md) for the full spec.
