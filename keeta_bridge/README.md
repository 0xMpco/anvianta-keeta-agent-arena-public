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

## Testnet Submit Placeholder

```bash
npm run submit:testnet
```

Required environment variables:

- `ANVIANTA_KEETA_ENABLE_SUBMIT=true`
- `ANVIANTA_KEETA_TESTNET_SEED_PLACEHOLDER`
- `ANVIANTA_KEETA_NETWORK=test`

If any guard is missing, the command fails safely with a clear message.

Current behavior intentionally does **not** submit any transaction yet.
It only initializes signer/client and returns:

- `SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING`

Exact anchor submission method must be confirmed from official Keeta SDK docs/examples.

## Safety

- No hardcoded seed/private key
- No blockchain writes by default
- No live trading
- No token launch
