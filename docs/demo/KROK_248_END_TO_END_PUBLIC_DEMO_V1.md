# KROK 248 — End-to-End Public Demo v1

This runbook provides one reviewer flow from web to local verification.

## One-command check
```bash
bin/agent-arena-run-public-demo-check
```

Outputs:
- `/Users/mapco/ai-lab/agent_arena/runtime/demo/public_demo_check_latest.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/demo/public_demo_check_report.md`

## Reviewer flow
1. Open public reviewer hub and inspect status/evidence cards.
2. Verify release gate and evidence pack status.
3. Verify public bundle locally (Python + TypeScript verifier).
4. Compare verifier outputs.
5. Verify Keeta receipt/report artifacts.
6. Review explicit limitations and pending explorer confirmation.

## Explicit boundaries
- No live Keeta submit required.
- Explorer confirmation remains pending and must not be claimed.
- No mainnet/production settlement/trustless verification/investment-performance claim.
