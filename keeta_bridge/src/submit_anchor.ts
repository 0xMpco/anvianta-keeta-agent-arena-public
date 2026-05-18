import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

import { buildBridgePayload, defaultAnchorPath, readAnchorEvent } from "./anchor_payload";

type SubmitMode = "metadata_set_info" | "test_send_reference" | "pending";

type SubmitStatus =
  | "TESTNET_SUBMIT_OK"
  | "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING";

type SubmitArtifact = {
  schema_version: "agent_arena.keeta_testnet_submit_result.v1";
  status: SubmitStatus;
  submit_status: SubmitStatus;
  network: "test";
  source_anchor_network: string;
  environment: string;
  mode: SubmitMode;
  signer_public_key: string;
  anchor_payload_hash: string;
  round_manifest_hash: string;
  manifest_chain_latest_hash?: string;
  tx_hash: string | null;
  notes: string[];
  raw_response_sanitized: Record<string, unknown> | null;
  output_json: string;
  output_report: string;
  generated_at: string;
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

function sanitizeValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map((entry) => sanitizeValue(entry));
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      const keyLower = k.toLowerCase();
      if (
        keyLower.includes("seed") ||
        keyLower.includes("private") ||
        keyLower.includes("secret") ||
        keyLower.includes("passphrase")
      ) {
        out[k] = "[REDACTED]";
      } else {
        out[k] = sanitizeValue(v);
      }
    }
    return out;
  }
  if (typeof value === "bigint") {
    return value.toString();
  }
  if (typeof value === "function") {
    return `[Function ${(value as Function).name || "anonymous"}]`;
  }
  return value;
}

function extractTxHash(response: Record<string, unknown> | null): string | null {
  if (!response) {
    return null;
  }

  const voteStaple = response.voteStaple as Record<string, unknown> | undefined;
  const voteHashCandidate =
    (voteStaple?.hash as string | undefined) ??
    (voteStaple?.voteHash as string | undefined) ??
    (voteStaple?.id as string | undefined);
  if (typeof voteHashCandidate === "string" && voteHashCandidate.trim().length > 0) {
    return voteHashCandidate;
  }

  const blocks = response.blocks as unknown;
  if (Array.isArray(blocks) && blocks.length > 0) {
    const canonical = JSON.stringify(sanitizeValue(blocks));
    const digest = crypto.createHash("sha256").update(canonical, "utf-8").digest("hex");
    return `sha256:${digest}`;
  }
  return null;
}

function buildReport(artifact: SubmitArtifact): string {
  const lines = [
    "# Keeta Testnet Submit Report",
    "",
    `- Submit status: \`${artifact.submit_status}\``,
    `- Network: \`${artifact.network}\``,
    `- Source anchor network: \`${artifact.source_anchor_network}\``,
    `- Environment: \`${artifact.environment}\``,
    `- Mode: \`${artifact.mode}\``,
    `- Signer public key: \`${artifact.signer_public_key}\``,
    `- Anchor payload hash: \`${artifact.anchor_payload_hash}\``,
    `- Round manifest hash: \`${artifact.round_manifest_hash}\``,
    `- Manifest chain latest hash: \`${artifact.manifest_chain_latest_hash ?? "n/a"}\``,
    `- Tx hash/id: \`${artifact.tx_hash ?? "n/a"}\``,
    "",
    "## Notes",
    "",
  ];
  for (const note of artifact.notes) {
    lines.push(`- ${note}`);
  }
  return lines.join("\n") + "\n";
}

function validateMode(rawMode: string | undefined): SubmitMode {
  if (!rawMode || rawMode.trim().length === 0 || rawMode === "auto") {
    return "pending";
  }
  if (rawMode === "metadata_set_info" || rawMode === "test_send_reference") {
    return rawMode;
  }
  throw new Error(
    `Invalid ANVIANTA_KEETA_ANCHOR_MODE='${rawMode}'. Supported: auto, metadata_set_info, test_send_reference.`,
  );
}

function writeArtifact(artifact: SubmitArtifact): SubmitArtifact {
  const runtimeDir = path.resolve(process.cwd(), "../runtime/keeta");
  fs.mkdirSync(runtimeDir, { recursive: true });
  fs.writeFileSync(artifact.output_json, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  fs.writeFileSync(artifact.output_report, buildReport(artifact), "utf-8");
  return artifact;
}

export async function runSubmitTestnet(anchorPath = defaultAnchorPath()): Promise<SubmitArtifact> {
  assertEnv("ANVIANTA_KEETA_ENABLE_SUBMIT", "true");
  const seed = assertEnv("ANVIANTA_KEETA_SEED");
  const sdkNetwork = assertEnv("ANVIANTA_KEETA_NETWORK", "test") as "test";
  const requestedMode = validateMode(process.env.ANVIANTA_KEETA_ANCHOR_MODE?.trim().toLowerCase());

  const anchor = readAnchorEvent(anchorPath);
  const bridgePayload = buildBridgePayload(anchor);
  const runtimeDir = path.resolve(process.cwd(), "../runtime/keeta");
  const outJson = path.resolve(runtimeDir, "keeta_testnet_submit_result_v1.json");
  const outReport = path.resolve(runtimeDir, "keeta_testnet_submit_report.md");
  const signer = KeetaNet.lib.Account.fromSeed(seed, 0);
  const signerPublicKey = signer.publicKeyString.get();
  const client = KeetaNet.UserClient.fromNetwork(sdkNetwork, signer);
  const hasSetInfo = typeof client.setInfo === "function";
  const hasSend = typeof client.send === "function";

  const notes: string[] = [
    "Submission is guarded by explicit environment flags.",
    "No seed or private key is persisted to artifacts.",
  ];
  let mode: SubmitMode = requestedMode;
  let txResponse: Record<string, unknown> | null = null;
  let submitStatus: SubmitStatus = "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING";

  if (mode === "pending") {
    mode = hasSetInfo ? "metadata_set_info" : "pending";
  }

  if (mode === "metadata_set_info" && hasSetInfo) {
    const anchorReference = {
      project: bridgePayload.project,
      proof_type: bridgePayload.proof_type,
      payload_hash: bridgePayload.payload_hash,
      round_manifest_hash: bridgePayload.round_manifest_hash,
      manifest_chain_latest_hash: bridgePayload.manifest_chain_latest_hash ?? null,
      created_at: bridgePayload.created_at,
    };
    const metadata = Buffer.from(JSON.stringify(anchorReference), "utf-8").toString("base64");
    const result = await client.setInfo({
      name: "ANVIANTA",
      description: "ANVIANTA KEETA_PROOF_ANCHOR reference payload hash",
      metadata,
    });
    txResponse = sanitizeValue(result) as Record<string, unknown>;
    submitStatus = "TESTNET_SUBMIT_OK";
    notes.push("Used official UserClient.setInfo metadata path to anchor compact proof reference.");
    notes.push("This is an account metadata anchor reference, not a dedicated immutable anchor primitive.");
  } else if (mode === "test_send_reference") {
    const recipient = assertEnv("ANVIANTA_KEETA_RECIPIENT");
    if (!hasSend) {
      throw new Error("SDK send method is unavailable; cannot run test_send_reference.");
    }
    const externalRef = `ANVIANTA_REF:${bridgePayload.payload_hash}`;
    const result = await client.send(recipient, 1n, client.baseToken, externalRef);
    txResponse = sanitizeValue(result) as Record<string, unknown>;
    submitStatus = "TESTNET_SUBMIT_OK";
    notes.push("Executed reference-only testnet transfer via official UserClient.send.");
    notes.push("This is not a true data anchor; it only carries an external reference string.");
  } else {
    notes.push(
      "No official dedicated anchor/memo/storage method was confirmed in this bridge path. Submission remains pending.",
    );
    if (!hasSetInfo) {
      notes.push("UserClient.setInfo metadata method was not available at runtime.");
    }
    notes.push("Use ANVIANTA_KEETA_ANCHOR_MODE=test_send_reference with recipient for optional reference tx.");
  }

  const artifact: SubmitArtifact = {
    schema_version: "agent_arena.keeta_testnet_submit_result.v1",
    status: submitStatus,
    submit_status: submitStatus,
    network: sdkNetwork,
    source_anchor_network: anchor.network,
    environment: anchor.environment,
    mode,
    signer_public_key: signerPublicKey,
    anchor_payload_hash: bridgePayload.payload_hash,
    round_manifest_hash: bridgePayload.round_manifest_hash,
    manifest_chain_latest_hash: bridgePayload.manifest_chain_latest_hash,
    tx_hash: extractTxHash(txResponse),
    notes,
    raw_response_sanitized: txResponse,
    output_json: outJson,
    output_report: outReport,
    generated_at: new Date().toISOString(),
  };
  return writeArtifact(artifact);
}

if (require.main === module) {
  runSubmitTestnet()
    .then((result) => {
      process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
    })
    .catch((error) => {
      const message = error instanceof Error ? error.message : String(error);
      process.stderr.write(`Keeta bridge submit failed safely: ${message}\n`);
      process.exit(1);
    });
}
