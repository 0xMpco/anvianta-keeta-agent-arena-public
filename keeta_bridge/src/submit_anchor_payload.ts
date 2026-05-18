import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

const CONFIRM_PHRASE = "I_UNDERSTAND_THIS_SUBMITS_TO_KEETA_TESTNET";

function assertEnv(name: string, expected?: string): string {
  const value = process.env[name];
  if (!value || value.trim().length === 0) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  if (expected && value !== expected) {
    throw new Error(`Invalid ${name}. Expected '${expected}'.`);
  }
  return value;
}

function validateSeed(seed: string): void {
  if (!/^[0-9a-fA-F]{64}$/.test(seed)) {
    throw new Error("ANVIANTA_KEETA_SEED must be exactly 64 hex chars.");
  }
}

function sanitize(value: unknown): unknown {
  if (Array.isArray(value)) return value.map((x) => sanitize(x));
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      const lower = k.toLowerCase();
      if (lower.includes("seed") || lower.includes("secret") || lower.includes("private")) {
        out[k] = "[REDACTED]";
      } else {
        out[k] = sanitize(v);
      }
    }
    return out;
  }
  return value;
}

function extractTxHash(response: Record<string, unknown> | null): string | null {
  if (!response) return null;
  const voteStaple = response.voteStaple as Record<string, unknown> | undefined;
  const direct =
    (voteStaple?.hash as string | undefined) ??
    (voteStaple?.voteHash as string | undefined) ??
    (voteStaple?.id as string | undefined);
  if (typeof direct === "string" && direct.trim().length > 0) return direct;
  return null;
}

function validateDescription(description: string): string {
  const d = description.trim();
  if (d.length < 12 || d.length > 256) {
    throw new Error("metadata description must be 12..256 chars.");
  }
  if (!d.toLowerCase().includes("anvianta") || !d.toLowerCase().includes("testnet")) {
    throw new Error("metadata description must mention ANVIANTA and testnet context.");
  }
  return d;
}

async function main(): Promise<void> {
  assertEnv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "1");
  assertEnv("ANVIANTA_KEETA_TESTNET_NETWORK", "test");
  assertEnv("ANVIANTA_KEETA_MANUAL_CONFIRM", CONFIRM_PHRASE);
  const seed = assertEnv("ANVIANTA_KEETA_SEED");
  validateSeed(seed);

  const payloadPath = path.resolve(
    process.cwd(),
    process.env.ANVIANTA_KEETA_ANCHOR_PAYLOAD_PATH ?? "../runtime/keeta/anchor_payload_latest.json",
  );
  const timeoutMs = Number.parseInt(process.env.ANVIANTA_KEETA_SUBMIT_TIMEOUT_MS ?? "120000", 10);

  if (!fs.existsSync(payloadPath)) {
    throw new Error(`anchor payload not found: ${payloadPath}`);
  }

  const payloadRaw = fs.readFileSync(payloadPath, "utf-8");
  const payloadHash = `sha256:${crypto.createHash("sha256").update(payloadRaw, "utf-8").digest("hex")}`;
  const metadata = Buffer.from(payloadRaw, "utf-8").toString("base64");
  const description = validateDescription(
    process.env.ANVIANTA_KEETA_METADATA_DESCRIPTION ??
      "ANVIANTA testnet proof bundle payload hash reference",
  );

  const signer = KeetaNet.lib.Account.fromSeed(seed, 0);
  const account = signer.publicKeyString.get();
  const client = KeetaNet.UserClient.fromNetwork("test", signer);

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response: Record<string, unknown> | null = null;
  try {
    const result = await client.setInfo({
      name: "ANVIANTA",
      description,
      metadata,
    });
    response = sanitize(result) as Record<string, unknown>;
  } finally {
    clearTimeout(timer);
  }

  const ts = new Date().toISOString().replace(/[:.]/g, "-");
  const outDir = path.resolve(process.cwd(), "../runtime/keeta/anchor_submissions");
  fs.mkdirSync(outDir, { recursive: true });
  const outputPath = path.resolve(outDir, `${ts}_submit.json`);

  const artifact = {
    schema_version: "anvianta.keeta_anchor_submit.v1",
    project: "ANVIANTA",
    brand: "ANVIANTA",
    system: "ANVIANTA Proof Bundle Anchor Pipeline",
    status: "TESTNET_SUBMIT_OK",
    created_at: new Date().toISOString(),
    network: "test",
    account,
    payload_path: payloadPath,
    payload_hash: payloadHash,
    sdk_methods_used: ["UserClient.fromNetwork", "UserClient.setInfo"],
    metadata_description: description,
    tx_hash: extractTxHash(response),
    raw_response_sanitized: response,
    timeout_ms: timeoutMs,
    explorer_confirmed: false,
  };
  fs.writeFileSync(outputPath, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  process.stdout.write(`${JSON.stringify({ status: "OK", output: outputPath, payload_hash: payloadHash })}\n`);
}

main().catch((err: unknown) => {
  const msg = err instanceof Error ? err.message : String(err);
  process.stderr.write(`Keeta anchor submit failed safely: ${msg}\n`);
  process.exit(1);
});
