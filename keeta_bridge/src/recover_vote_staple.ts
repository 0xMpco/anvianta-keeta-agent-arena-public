import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

type RecoverStatus = "TESTNET_RECOVER_OK" | "TESTNET_RECOVER_NO_PENDING_STAPLE";

type RecoverArtifact = {
  schema_version: "agent_arena.keeta_testnet_recover_result.v1";
  status: RecoverStatus;
  recover_status: RecoverStatus;
  network: "test";
  signer_public_key: string;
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

function buildReport(artifact: RecoverArtifact): string {
  const lines = [
    "# Keeta Testnet Recover Report",
    "",
    `- Recover status: \`${artifact.recover_status}\``,
    `- Network: \`${artifact.network}\``,
    `- Signer public key: \`${artifact.signer_public_key}\``,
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

function writeArtifact(artifact: RecoverArtifact): RecoverArtifact {
  fs.writeFileSync(artifact.output_json, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  fs.writeFileSync(artifact.output_report, buildReport(artifact), "utf-8");
  return artifact;
}

export async function runRecoverTestnet(): Promise<RecoverArtifact> {
  assertEnv("ANVIANTA_KEETA_ENABLE_SUBMIT", "true");
  const seed = assertEnv("ANVIANTA_KEETA_SEED");
  const sdkNetwork = assertEnv("ANVIANTA_KEETA_NETWORK", "test") as "test";

  const runtimeDir = path.resolve(process.cwd(), "../runtime/keeta");
  fs.mkdirSync(runtimeDir, { recursive: true });

  const outJson = path.resolve(runtimeDir, "keeta_testnet_recover_result_v1.json");
  const outReport = path.resolve(runtimeDir, "keeta_testnet_recover_report.md");

  const signer = KeetaNet.lib.Account.fromSeed(seed, 0);
  const signerPublicKey = signer.publicKeyString.get();
  const client = KeetaNet.UserClient.fromNetwork(sdkNetwork, signer);

  const raw = await client.recover(true);
  const sanitized = sanitizeValue(raw) as Record<string, unknown> | null;
  const txHash = extractTxHash(sanitized);

  const recoverStatus: RecoverStatus = txHash ? "TESTNET_RECOVER_OK" : "TESTNET_RECOVER_NO_PENDING_STAPLE";

  const artifact: RecoverArtifact = {
    schema_version: "agent_arena.keeta_testnet_recover_result.v1",
    status: recoverStatus,
    recover_status: recoverStatus,
    network: sdkNetwork,
    signer_public_key: signerPublicKey,
    tx_hash: txHash,
    notes: [
      "Recover is manually operator-triggered and testnet-only.",
      "No seed or private key is persisted to artifacts.",
      "Recover may publish vote-staple state when SDK publish=true path is used.",
    ],
    raw_response_sanitized: sanitized,
    output_json: outJson,
    output_report: outReport,
    generated_at: new Date().toISOString(),
  };

  return writeArtifact(artifact);
}

if (require.main === module) {
  runRecoverTestnet()
    .then((result) => {
      process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
    })
    .catch((error) => {
      const message = error instanceof Error ? error.message : String(error);
      process.stderr.write(`Keeta bridge recover failed safely: ${message}\n`);
      process.exit(1);
    });
}
