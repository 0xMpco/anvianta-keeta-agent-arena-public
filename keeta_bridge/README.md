# ANVIANTA Keeta SDK Bridge (TypeScript)

This folder provides an isolated TypeScript bridge for Keeta SDK integration.

- Official SDK package: `@keetanetwork/keetanet-client`
- Default mode: dry-run only
- Submission: explicitly guarded, disabled by default

## Install

```bash
cd /Users/mapco/ai-lab/agent_arena/keeta_bridge
npm install
```

## Build

```bash
npm run build
```

## Dry Run

```bash
npm run dry-run
```

Reads:

- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_anchor_event_v1.json`

Writes:

- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_bridge_dry_run_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_bridge_dry_run_report.md`

## SDK Introspection

```bash
npm run introspect
```

Writes:

- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_sdk_introspection_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_sdk_introspection_report.md`

## Guarded Testnet Submit

```bash
npm run submit:testnet
```

Required environment variables:

- `ANVIANTA_KEETA_ENABLE_SUBMIT=true`
- `ANVIANTA_KEETA_TESTNET_SEED_PLACEHOLDER`
- `ANVIANTA_KEETA_NETWORK=test`
- Optional `ANVIANTA_KEETA_ANCHOR_MODE`
- Optional `ANVIANTA_KEETA_RECIPIENT` (required for `test_send_reference` mode)

If any guard is missing, the command fails safely with a clear message.

Modes:

- `metadata_set_info`: uses official `UserClient.setInfo(...)` metadata path for compact anchor reference payload.
- `test_send_reference`: optional reference-only transfer using official `UserClient.send(...)`; not a true data anchor.
- pending: returns `SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING` when no safe/confirmed path is selected.

Submit artifacts:

- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_testnet_submit_result_v1.json`
- `/Users/mapco/ai-lab/agent_arena/runtime/keeta/keeta_testnet_submit_report.md`

## Safety

- No hardcoded seed/private key
- No blockchain writes by default
- No live trading
- No token launch
