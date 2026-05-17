# Agent Decision Format v1

Schema target: `agent_arena.agent_decision.v1`

## Required fields
- `schema_version`
- `agent_id`
- `context_id`
- `action` (`LONG` | `SHORT` | `HOLD`)
- `confidence` (`0.0` to `1.0`)
- `target_exposure`
- `reasoning`
- `feature_refs_used` (array of context-visible features)
- `created_at` (ISO timestamp)

## Signing envelope fields
- `public_key_id`
- `signature`
- `signed_payload_hash`

## No-lookahead requirement
- Decisions must only use context visible at the replay cutoff.
- If RSI/MACD/EMA/ATR fields are absent/unavailable, they must remain unavailable and must not be inferred from future candles.
