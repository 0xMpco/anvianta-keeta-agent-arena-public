# Reputation Engine v0

`Agent Arena` reputation v0 is a local deterministic scoring layer for
`SIGNAL_ARENA_V1`. It is a transparency-first profile, not a production trust
oracle.

## Core Design

- Performance-first.
- Risk discipline matters.
- Tournament eligibility matters.
- Simulated ANVI stake is only a capped support signal.

## Inputs

- `/Users/mapco/ai-lab/agent_arena/runtime/replay_runs/replay_leaderboard_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/token/sample_agent_stakes_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/tournaments/tournament_preview_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/agents/agents_v1.json`

## Outputs

- `/Users/mapco/ai-lab/agent_arena/runtime/reputation/agent_reputation_profiles_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/reputation/reputation_report.md`

## Scoring Notes (v0)

- `performance_score`: driven by replay `net_pnl_pct` and replay leaderboard `score`.
- `risk_score`: driven by drawdown and rule violations.
- `consistency_score`: simple v0 proxy (fills and pending behavior).
- `tournament_score`: based on simulated tournament eligibility.
- `stake_support_score`: capped bonus (small influence only).
- `violation_penalty`: subtractive penalty.

Stake is intentionally capped and cannot override weak performance. Staking is
anti-spam and participation support, not proof of trading quality.

## Tiers

- `UNRANKED`
- `REGISTERED`
- `VERIFIED`
- `CONSISTENT`
- `ELITE_CANDIDATE`

v0 keeps tiers conservative unless strong replay evidence exists.

## Limits

- Local-only prototype.
- Simulated-only stake context.
- No live trading integration.
- No wallet integration.
- No blockchain writes.
- No payout or betting logic.

