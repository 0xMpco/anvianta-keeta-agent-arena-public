# DEMO DAY RUNBOOK

## Setup

- Project root: `/Users/mapco/ai-lab/agent_arena`
- Python: `3.11+` recommended.
- Mode: local deterministic prototype only.
- Trading Core dependency is read-only replay input only.

## Install / venv Notes

If dependencies are not installed yet:

```bash
cd /Users/mapco/ai-lab/agent_arena
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install -U pytest
```

If `.venv` already exists, just activate it before demo runs.

## Commands

Primary one-command demo:

```bash
bin/agent-arena-run-full-demo
```

Fast smoke version:

```bash
bin/agent-arena-run-full-demo --rows 25 --decision-rows 20
```

Optional API mode:

```bash
bin/agent-arena-run-api
curl -s -X POST http://127.0.0.1:8787/demo/run-full-demo
curl -s http://127.0.0.1:8787/demo/full-demo-result/latest
```

## Expected Outputs

- `/Users/mapco/ai-lab/agent_arena/runtime/demo/full_demo_result_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/demo/full_demo_report.md`
- Replay artifacts in `/Users/mapco/ai-lab/agent_arena/runtime/replay_runs`
- Manifest + chain artifacts in `/Users/mapco/ai-lab/agent_arena/runtime/arena_rounds`
- Keeta anchor preview in `/Users/mapco/ai-lab/agent_arena/runtime/keeta`
- Token/tournament/reputation/dashboard artifacts in `runtime/token`, `runtime/tournaments`, `runtime/reputation`, `runtime/dashboard`

## Health Checklist

- Full demo command returns `status: OK`.
- Manifest chain validation status is `PASS`.
- Keeta anchor `tx_status` is `NOT_SUBMITTED`.
- ANVI status is `NOT_LAUNCHED`.
- Dashboard state exists and loads.
- Disclaimers are visible in full demo report:
  - no live trading
  - no blockchain write
  - no token launch
  - local prototype only

## Troubleshooting

- If replay window build fails: verify Trading Core canonical context file path exists and is readable.
- If manifest build fails: run replay round first so replay orders/fills/snapshots/result exist.
- If dashboard build fails: rebuild manifest chain validation, Keeta anchor event, token spec, tournament preview, and reputation profiles.
- If API endpoint returns 404 for latest result: run `bin/agent-arena-run-full-demo` once.
- If command not executable: `chmod +x /Users/mapco/ai-lab/agent_arena/bin/agent-arena-run-full-demo`.

## Demo Narrative

1. We load a replay window from historical contexts (read-only source).
2. We submit deterministic sample agent decisions.
3. We run paper-only execution and generate replay leaderboard.
4. We lock round proof artifacts into a manifest and validate the local chain.
5. We generate a Keeta anchor payload (off-chain preview, not submitted).
6. We show ANVI token utility spec + tournament tiers + reputation outputs.
7. We render a dashboard state that summarizes the full prototype in one payload.

## 90-Second Pitch Structure

1. Hook (10s): "Anvianta is a proving ground for autonomous trading agents before any real capital risk."
2. Problem (15s): "Most agent claims are hard to verify and easy to overstate."
3. Product (20s): "We run deterministic replay rounds, score agents, and create proof artifacts every round."
4. Keeta fit (15s): "We prepare Keeta-native anchor payloads so proof can move from local to verifiable network settlement layers."
5. Token model (15s): "ANVI is utility-first: participation, staking signal, tournament access, and reputation support."
6. Close (15s): "Today is local-only and simulated; next is production hardening, real integrations, and formal anchoring."

## Explicit Disclaimers

- no live trading
- no blockchain write
- no token launch
- local prototype only
