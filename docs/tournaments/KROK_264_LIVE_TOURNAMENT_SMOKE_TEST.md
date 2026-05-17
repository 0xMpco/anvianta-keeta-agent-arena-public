# KROK 264 — Live Tournament Smoke Test (Paper/Demo)

This smoke test executes one end-to-end paper/demo tournament flow with external-agent-style participation.

## Command

```bash
bin/agent-arena-run-live-tournament-smoke-test
```

## Flow

- Initialize tournament smoke context.
- Create bounded replay window.
- Run OpenClaw-style external decision flow.
- Submit decision into paper/demo intake logic.
- Execute paper scoring and leaderboard.
- Run verifier reproduction layer.
- Capture failures and generate report artifacts.

## Artifacts

- `runtime/tournaments/live_tournament_smoke_test_latest.json`
- `runtime/tournaments/live_tournament_smoke_test_report.md`

## Failure Capture Fields

- invalid_decisions
- missing_signatures
- replay_desync
- bundle_mismatch
- verifier_mismatch
- leaderboard_inconsistencies

## Communication Guardrails

- This is not production trading.
- This is not decentralized verification.
- This is not institutional attestation.
- This does not imply profitability.
