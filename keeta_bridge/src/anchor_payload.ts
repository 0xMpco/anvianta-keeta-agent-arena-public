import fs from "node:fs";
import path from "node:path";

export type KeetaAnchorEvent = {
  payload_hash: string;
  round_manifest_hash: string;
  manifest_chain_latest_hash?: string;
  tx_status: string;
  environment: string;
  network: string;
  created_at?: string;
};

export type BridgePayload = {
  project: "ANVIANTA";
  proof_type: "KEETA_PROOF_ANCHOR";
  payload_hash: string;
  round_manifest_hash: string;
  manifest_chain_latest_hash?: string;
  created_at: string;
};

const REQUIRED_FIELDS = [
  "payload_hash",
  "round_manifest_hash",
  "tx_status",
  "environment",
  "network",
] as const;

function assertField(obj: Record<string, unknown>, key: string): void {
  const value = obj[key];
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(`Invalid anchor event. Missing or empty required field: ${key}`);
  }
}

export function defaultAnchorPath(): string {
  return path.resolve(process.cwd(), "../runtime/keeta/keeta_anchor_event_v1.json");
}

export function readAnchorEvent(anchorPath: string): KeetaAnchorEvent {
  if (!fs.existsSync(anchorPath)) {
    throw new Error(`Anchor event JSON not found: ${anchorPath}`);
  }
  const raw = fs.readFileSync(anchorPath, "utf-8");
  const parsed = JSON.parse(raw) as Record<string, unknown>;
  for (const key of REQUIRED_FIELDS) {
    assertField(parsed, key);
  }
  const payload = {
    payload_hash: String(parsed.payload_hash),
    round_manifest_hash: String(parsed.round_manifest_hash),
    manifest_chain_latest_hash:
      typeof parsed.manifest_chain_latest_hash === "string"
        ? String(parsed.manifest_chain_latest_hash)
        : undefined,
    tx_status: String(parsed.tx_status),
    environment: String(parsed.environment),
    network: String(parsed.network),
    created_at:
      typeof parsed.created_at === "string" && parsed.created_at.trim().length > 0
        ? String(parsed.created_at)
        : undefined,
  };
  return payload;
}

export function buildBridgePayload(anchor: KeetaAnchorEvent): BridgePayload {
  return {
    project: "ANVIANTA",
    proof_type: "KEETA_PROOF_ANCHOR",
    payload_hash: anchor.payload_hash,
    round_manifest_hash: anchor.round_manifest_hash,
    manifest_chain_latest_hash: anchor.manifest_chain_latest_hash,
    created_at: anchor.created_at ?? new Date().toISOString(),
  };
}
