# OpenClaw Decision Payload Examples v1

## Minimal Valid Example

```json
{
  "agent_id": "openclaw_real_agent_spike",
  "round_id": "openclaw_spike_round_001",
  "market_id": "btc_15m_demo",
  "action": "HOLD",
  "confidence": 0.55,
  "reasoning": "Spike-only deterministic response from bounded replay context.",
  "signed": false,
  "signature": null
}
```

## Action Constraint Example

Allowed actions are restricted to:

```json
["BUY_YES", "BUY_NO", "HOLD"]
```

Any action outside this set must be rejected.
