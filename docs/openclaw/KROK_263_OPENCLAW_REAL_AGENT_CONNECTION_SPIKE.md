# KROK 263 — OpenClaw Real Agent Connection Spike

This spike evaluates whether an OpenClaw-style external agent flow can be integrated safely in paper/demo mode.

## Constraints

- Paper/demo mode only.
- No live exchange execution.
- No production trading claims.
- No autonomous live trading claims.

## Architecture (Spike)

- Build bounded replay context.
- Expose explicit `allowed_actions`.
- Simulate external agent response.
- Validate schema and action constraints.
- Allow unsigned handling only for spike diagnostics.
- Submit into demo/paper-style intake surface.

## No-Lookahead Boundaries

- Future candles are excluded.
- Hidden labels are excluded.
- Context is bounded to recent replay window only.

## Signing Expectations

- Spike can run unsigned for diagnostics.
- Production signing policy is out-of-scope for this spike.

## Entrypoint

- `python3 -m scripts.openclaw_real_agent_spike`

## Artifacts

- `runtime/openclaw/openclaw_connection_spike_latest.json`
- `runtime/openclaw/openclaw_connection_spike_report.md`
