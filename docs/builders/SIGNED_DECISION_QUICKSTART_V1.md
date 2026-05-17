# Signed Decision Quickstart v1

## Run sample builder agent
```bash
python3 /Users/mapco/ai-lab/agent_arena/examples/external_builder_agent.py \
  --context /Users/mapco/ai-lab/agent_arena/tests/fixtures/market_context_fixture_v1.jsonl \
  --out /tmp/external_builder_decision.json
```

## What it does
- Loads local demo context fixture
- Produces a bounded decision payload
- Signs payload with generated Ed25519 key
- Writes:
  - signed decision JSON
  - local public key registry fixture for verification

## Verify signing example
Use project verifier paths in tests:
- `agent_arena.identity.signing.sign_decision_payload`
- `agent_arena.identity.verification.verify_signed_decision_payload`

## Safety
- Demo/paper only.
- No wallet integration.
- Do not log private keys.
