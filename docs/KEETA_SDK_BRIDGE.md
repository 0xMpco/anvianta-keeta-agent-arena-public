# KEETA SDK BRIDGE

## Purpose

Krok 17 adds an optional TypeScript integration boundary for Keeta SDK usage while keeping the Anvianta core Python kernel unchanged and local-only by default.

Bridge folder:

- `/Users/mapco/ai-lab/agent_arena/keeta_bridge`

Official SDK package:

- `@keetanetwork/keetanet-client`

## Dry-Run Flow (Default)

1. Read existing anchor event artifact:
   - `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_anchor_event_v1.json`
2. Validate required source fields:
   - `payload_hash`
   - `round_manifest_hash`
   - `tx_status`
   - `environment`
   - `network`
3. Build compact bridge payload:
   - `project: ANVIANTA`
   - `proof_type: KEETA_PROOF_ANCHOR`
   - `payload_hash`
   - `round_manifest_hash`
   - `manifest_chain_latest_hash` (if present)
   - `created_at`
4. Write dry-run outputs:
   - `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_bridge_dry_run_v1.json`
   - `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_bridge_dry_run_report.md`

Dry-run command paths:

- Node directly: `cd /Users/mapco/ai-lab/agent_arena/keeta_bridge && npm run dry-run`
- Python wrapper: `bin/agent-arena-run-keeta-bridge-dry-run`
- API: `POST /keeta/bridge/dry-run`

## Install / Build

```bash
cd /Users/mapco/ai-lab/agent_arena/keeta_bridge
npm install
npm run build
```

## Testnet Submit Guardrails

`npm run submit:testnet` is guarded and requires all of:

- `ANVIANTA_KEETA_ENABLE_SUBMIT=true`
- `ANVIANTA_KEETA_TESTNET_SEED_PLACEHOLDER`
- `ANVIANTA_KEETA_NETWORK=test`

Optional:

- `ANVIANTA_KEETA_ANCHOR_MODE`
- `ANVIANTA_KEETA_RECIPIENT` (required when `ANVIANTA_KEETA_ANCHOR_MODE=test_send_reference`)

If guards are missing, submit fails safely with a clear error.

## SDK Introspection

Run:

```bash
cd /Users/mapco/ai-lab/agent_arena/keeta_bridge
npm run introspect
```

Outputs:

- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_sdk_introspection_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_sdk_introspection_report.md`

## Submit Modes

1. `metadata_set_info` (primary when available):
   - Uses official `UserClient.setInfo(...)` metadata write with compact anchor reference payload.
2. `test_send_reference` (explicit fallback only):
   - Uses official `UserClient.send(...)` and is labeled reference-only, not true data anchoring.
3. pending:
   - Returns `SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING` when no safe official path is confirmed for current mode/capabilities.

Submit output (if attempted) is written to:

- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_testnet_submit_result_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_testnet_submit_report.md`

## API

- `POST /keeta/bridge/dry-run`
- `GET /keeta/bridge/dry-run/latest`
- `GET /keeta/sdk/introspection/latest`

Submit policy:

- No API submit endpoint.
- Manual CLI executor is the only submit boundary.

## Discovery Notes

- `/Users/mapco/ai-lab/agent_arena/docs/KEETA_TESTNET_SUBMIT_DISCOVERY.md`

## Security / Safety

- No hardcoded keys.
- No private key committed to repository.
- No blockchain writes by default.
- No token launch.
- No live trading.
- Trading Core untouched (read-only replay inputs remain in existing pipeline).
