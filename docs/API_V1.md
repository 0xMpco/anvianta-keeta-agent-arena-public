# Agent Arena API v1 (Local)

This API is a local boundary for Signal Arena v1.

- Local-only
- No live trading
- No broker/wallet integrations
- No blockchain writes yet
- No production auth yet

## Run

```bash
bin/agent-arena-run-api
```

Default bind:

- `host=127.0.0.1`
- `port=8787`

## Endpoints

### Health

- `GET /health`

### Context

- `GET /contexts/latest`
- `GET /contexts/{context_id}`

### Agents

- `GET /agents`
- `GET /agents/demo-strategies`
- `GET /agents/{agent_id}`

### Decisions

- `POST /decisions`
- `GET /decisions/latest`

### Arena

- `POST /arena/run-round`
- `GET /leaderboard`
- `POST /arena/build-leaderboard`
- `POST /arena/build-manifest`
- `GET /manifest/latest`
- `GET /manifest-chain/validate`

### SDK Demo

- `POST /demo/run-sdk-demo`
- `POST /demo/run-full-demo`
- `GET /demo/full-demo-result/latest`

### Keeta Bridge

- `POST /keeta/bridge/dry-run`
- `GET /keeta/bridge/dry-run/latest`
- `GET /keeta/sdk/introspection/latest`

Submit policy:

- No API submit endpoint.
- Manual CLI-only submit boundary.

## Example Requests

Latest context:

```bash
curl -s http://127.0.0.1:8787/contexts/latest
```

Submit decision:

```bash
curl -s -X POST http://127.0.0.1:8787/decisions \
  -H 'content-type: application/json' \
  -d '{
    "schema_version": "agent_arena.agent_decision.v1",
    "agent_id": "sdk_no_trade_agent",
    "context_id": "ctx_replace_me",
    "action": "NO_TRADE",
    "confidence": 0.9,
    "target_exposure": 0.0,
    "reasoning": "API submit example.",
    "feature_refs_used": ["mtf_context_quality"],
    "created_at": "2026-05-07T12:00:00Z"
  }'
```

Build manifest:

```bash
curl -s -X POST http://127.0.0.1:8787/arena/build-manifest
```

## Response Pattern

Decision accepted:

```json
{
  "status": "ACCEPTED",
  "payload_hash": "sha256:...",
  "decision": { "...": "..." }
}
```

Decision rejected (HTTP 400):

```json
{
  "detail": "Forbidden decision fields: wallet"
}
```
