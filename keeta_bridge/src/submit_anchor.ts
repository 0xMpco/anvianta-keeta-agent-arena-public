import * as KeetaNet from "@keetanetwork/keetanet-client";

import { buildBridgePayload, defaultAnchorPath, readAnchorEvent } from "./anchor_payload";

type SubmitResult = {
  schema_version: "agent_arena.keeta_bridge_submit_attempt.v1";
  status: "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING";
  submit_status: "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING";
  network: string;
  environment: string;
  bridge_payload: ReturnType<typeof buildBridgePayload>;
  client_initialized: boolean;
  note: string;
};

function assertEnv(name: string, expected?: string): string {
  const value = process.env[name];
  if (!value || value.trim().length === 0) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  if (expected && value !== expected) {
    throw new Error(`Invalid ${name}. Expected '${expected}', got '${value}'.`);
  }
  return value;
}

export function runSubmitPlaceholder(anchorPath = defaultAnchorPath()): SubmitResult {
  assertEnv("ANVIANTA_KEETA_ENABLE_SUBMIT", "true");
  const seed = assertEnv("ANVIANTA_KEETA_SEED");
  assertEnv("ANVIANTA_KEETA_NETWORK", "test");
  const network: "test" = "test";
  const anchor = readAnchorEvent(anchorPath);
  const bridgePayload = buildBridgePayload(anchor);

  // Intentionally do not submit any transaction until exact anchor method is confirmed from SDK docs/examples.
  const signer = KeetaNet.lib.Account.fromSeed(seed, 0);
  const client = KeetaNet.UserClient.fromNetwork(network, signer);
  const clientInitialized = Boolean(client && signer);

  return {
    schema_version: "agent_arena.keeta_bridge_submit_attempt.v1",
    status: "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING",
    submit_status: "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING",
    network: anchor.network,
    environment: anchor.environment,
    bridge_payload: bridgePayload,
    client_initialized: clientInitialized,
    note: "Exact anchor submit SDK method is pending confirmation from official Keeta SDK docs/examples. No transaction submitted.",
  };
}

if (require.main === module) {
  try {
    const result = runSubmitPlaceholder();
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(`Keeta bridge submit placeholder failed safely: ${message}\n`);
    process.exit(1);
  }
}
