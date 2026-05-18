/**
 * ANVIANTA Keeta testnet anchor payload receipt verifier (read-only).
 *
 * Invariants:
 *   - read-only: no setInfo, no recover(true), no send
 *   - no seed required or used
 *
 * Verification rules (must stay consistent):
 *   - payload_hash_match && set_info_block_found  -> PASS / sdk_state_payload_hash_confirmed
 *   - payload_hash_match && !set_info_block_found -> WARN / sdk_state_metadata_confirmed_block_missing
 *   - metadata_found && !payload_hash_match       -> FAIL / sdk_state_verification_failed
 *   - !metadata_found                             -> FAIL / sdk_state_verification_failed
 *
 * SET_INFO block discovery:
 *   The previous heuristic of searching for the lowercase string "set_info"
 *   in JSON.stringify(block) is unreliable because operation.type is
 *   serialized as the numeric enum (SET_INFO = 2). We instead walk every
 *   block returned by Client.getChain, decode block.operations, look for
 *   operations with type === SET_INFO (2) and compare each operation's
 *   metadata (base64 string) to the expected metadata bytes by sha256.
 */

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

const SCHEMA_VERSION = "anvianta.keeta_anchor_receipt.v1";
const SET_INFO_OPERATION_TYPE = 2;

type MethodRecord = {
  method: string;
  outcome: "success" | "failure";
  error: string | null;
};

type MatchingCandidate = {
  block_hash: string;
  chain_index: number | null;
  block_height: number | null;
  block_timestamp: string | null;
  operation_index: number;
  computed_payload_hash: string;
};

type VerificationResult = "PASS" | "WARN" | "FAIL";
type Confidence =
  | "sdk_state_payload_hash_confirmed"
  | "sdk_state_metadata_confirmed_block_missing"
  | "sdk_state_verification_failed";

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

function sha256Hex(bytes: Buffer): string {
  return crypto.createHash("sha256").update(bytes).digest("hex");
}

function safeToJson(blk: unknown): Record<string, unknown> | null {
  if (!blk || typeof blk !== "object") return null;
  const obj = blk as { toJSON?: () => unknown };
  if (typeof obj.toJSON === "function") {
    try {
      const j = obj.toJSON();
      if (j && typeof j === "object" && !Array.isArray(j)) {
        return j as Record<string, unknown>;
      }
    } catch {
      return null;
    }
  }
  if (!Array.isArray(blk)) return blk as Record<string, unknown>;
  return null;
}

function pickHashString(blk: unknown, asJson: Record<string, unknown> | null): string | null {
  if (asJson) {
    const candidate = asJson.$hash ?? asJson.hash;
    if (typeof candidate === "string" && candidate.length > 0) return candidate;
    if (candidate && typeof (candidate as { toString?: () => string }).toString === "function") {
      const s = (candidate as { toString: () => string }).toString();
      if (typeof s === "string" && /^[0-9A-Fa-f]{40,}$/.test(s)) return s;
    }
  }
  const direct = (blk as { hash?: unknown; $hash?: unknown } | null) ?? null;
  if (direct) {
    const c = direct.hash ?? direct.$hash;
    if (typeof c === "string" && c.length > 0) return c;
    if (c && typeof (c as { toString?: () => string }).toString === "function") {
      const s = (c as { toString: () => string }).toString();
      if (typeof s === "string" && /^[0-9A-Fa-f]{40,}$/.test(s)) return s;
    }
  }
  return null;
}

function findSetInfoCandidates(
  blockJson: Record<string, unknown> | null,
  blockHash: string | null,
  expectedHashHex: string,
  chainIndex: number | null,
): MatchingCandidate[] {
  const out: MatchingCandidate[] = [];
  if (!blockJson || !blockHash) return out;
  const ops = blockJson.operations;
  if (!Array.isArray(ops)) return out;
  for (let i = 0; i < ops.length; i++) {
    const op = ops[i];
    if (!op || typeof op !== "object") continue;
    const opType = (op as Record<string, unknown>).type;
    const opTypeStr = typeof opType === "string" ? opType.toUpperCase() : null;
    const isSetInfo =
      opType === SET_INFO_OPERATION_TYPE ||
      opTypeStr === "SET_INFO" ||
      opTypeStr === "SETINFO";
    if (!isSetInfo) continue;
    const meta = (op as Record<string, unknown>).metadata;
    if (typeof meta !== "string" || meta.length === 0) continue;
    let decoded: Buffer;
    try {
      decoded = Buffer.from(meta, "base64");
    } catch {
      continue;
    }
    const computed = sha256Hex(decoded);
    if (computed.toLowerCase() === expectedHashHex.toLowerCase()) {
      const blockHeight = pickNumber(blockJson, ["height", "blockHeight", "index", "blockIndex"]);
      const blockTimestamp = pickTimestamp(blockJson);
      out.push({
        block_hash: blockHash,
        chain_index: chainIndex,
        block_height: blockHeight,
        block_timestamp: blockTimestamp,
        operation_index: i,
        computed_payload_hash: `sha256:${computed.toLowerCase()}`,
      });
    }
  }
  return out;
}

function pickNumber(obj: Record<string, unknown>, keys: string[]): number | null {
  for (const key of keys) {
    const value = obj[key];
    if (typeof value === "number" && Number.isFinite(value)) return value;
    if (typeof value === "string" && /^\d+$/.test(value)) return Number.parseInt(value, 10);
  }
  return null;
}

function pickTimestamp(obj: Record<string, unknown>): string | null {
  for (const key of ["timestamp", "createdAt", "created_at", "time", "blockTime"]) {
    const value = obj[key];
    if (typeof value === "string" && value.length > 0) return value;
    if (typeof value === "number" && Number.isFinite(value)) {
      const millis = value > 10_000_000_000 ? value : value * 1000;
      return new Date(millis).toISOString();
    }
  }
  return null;
}

async function main(): Promise<void> {
  assertEnv("ANVIANTA_KEETA_TESTNET_NETWORK", "test");

  const submitPath = path.resolve(
    process.cwd(),
    process.env.ANVIANTA_KEETA_SUBMIT_ARTIFACT_PATH ??
      "../runtime/keeta/anchor_submissions/latest_submit.json",
  );
  const payloadHashPath = path.resolve(
    process.cwd(),
    process.env.ANVIANTA_KEETA_PAYLOAD_HASH_PATH ??
      "../runtime/keeta/anchor_payload_latest.sha256",
  );
  const maxChainBlocksEnv = Number.parseInt(
    process.env.ANVIANTA_KEETA_VERIFY_MAX_CHAIN_BLOCKS ?? "200",
    10,
  );
  const maxChainBlocks = Number.isFinite(maxChainBlocksEnv) && maxChainBlocksEnv > 0
    ? maxChainBlocksEnv
    : 200;

  if (!fs.existsSync(submitPath)) {
    throw new Error(`submit artifact not found: ${submitPath}`);
  }
  if (!fs.existsSync(payloadHashPath)) {
    throw new Error(`payload hash file not found: ${payloadHashPath}`);
  }

  const submit = JSON.parse(fs.readFileSync(submitPath, "utf-8")) as Record<string, unknown>;
  const account = String(submit.account ?? "");
  if (!account) throw new Error("submit artifact missing account");
  const candidateTxHash = typeof submit.tx_hash === "string" && submit.tx_hash.length > 0
    ? (submit.tx_hash as string)
    : null;

  const expectedPayloadHash = fs.readFileSync(payloadHashPath, "utf-8").trim();
  const expectedHashHex = expectedPayloadHash.startsWith("sha256:")
    ? expectedPayloadHash.slice("sha256:".length)
    : expectedPayloadHash;

  const methods: MethodRecord[] = [];
  const sdkMethodsUsed: string[] = [];
  const failureReasons: string[] = [];
  const warnings: string[] = [];

  const client = KeetaNet.Client.fromNetwork("test");
  sdkMethodsUsed.push("Client.fromNetwork");

  // --- account-level payload hash check ---
  const accountInfo = await client.getAccountInfo(account);
  sdkMethodsUsed.push("Client.getAccountInfo");
  methods.push({ method: "Client.getAccountInfo", outcome: "success", error: null });

  const metadataBase64Raw =
    accountInfo && typeof accountInfo === "object"
      ? (accountInfo.info as Record<string, unknown> | undefined)?.metadata
      : undefined;
  const metadataFound = typeof metadataBase64Raw === "string" && metadataBase64Raw.length > 0;
  let computedPayloadHash: string | null = null;
  if (metadataFound) {
    const decoded = Buffer.from(metadataBase64Raw as string, "base64");
    computedPayloadHash = `sha256:${sha256Hex(decoded).toLowerCase()}`;
  } else {
    failureReasons.push(
      "Account info has no metadata field; the latest setInfo metadata may have been overwritten or never set. Keeta setInfo stores only the latest metadata blob on the account — prior payload bytes must be recovered through history/chain blocks.",
    );
  }
  const payloadHashMatch =
    computedPayloadHash !== null &&
    computedPayloadHash.toLowerCase() === expectedPayloadHash.toLowerCase();
  if (metadataFound && !payloadHashMatch) {
    failureReasons.push(
      `Account metadata payload hash mismatch: expected ${expectedPayloadHash}, computed ${computedPayloadHash}. The current account metadata does not contain the recorded ANVIANTA payload bytes; Keeta setInfo stores latest metadata only, so a newer submit may have overwritten it.`,
    );
  }

  // --- chain walk to find SET_INFO block for this payload ---
  // Client.getChain returns full Block[] (newest-first); each block's
  // toJSON() already exposes operations, so we do NOT need per-block
  // getBlock round-trips. We bound the request with a depth limit.
  const chainBlocks = await client.getChain(account, { depth: maxChainBlocks });
  sdkMethodsUsed.push("Client.getChain");
  methods.push({ method: "Client.getChain", outcome: "success", error: null });

  const chainArray: unknown[] = Array.isArray(chainBlocks) ? chainBlocks : [];
  let checkedChainBlocksCount = 0;
  const matchingCandidates: MatchingCandidate[] = [];
  const chainWalkLimitHit = chainArray.length >= maxChainBlocks;

  // Optional single-call fast-path: direct block lookup by submit.tx_hash.
  if (candidateTxHash) {
    try {
      const blk = await client.getBlock(candidateTxHash);
      sdkMethodsUsed.push("Client.getBlock");
      methods.push({ method: "Client.getBlock", outcome: "success", error: null });
      const blkJson = safeToJson(blk);
      const blkHash = pickHashString(blk, blkJson) ?? candidateTxHash;
      for (const cand of findSetInfoCandidates(blkJson, blkHash, expectedHashHex, null)) {
        matchingCandidates.push(cand);
      }
    } catch (err) {
      methods.push({
        method: "Client.getBlock",
        outcome: "failure",
        error: err instanceof Error ? err.message : String(err),
      });
      warnings.push(
        `Direct getBlock(submit.tx_hash=${candidateTxHash}) failed; using chain walk only.`,
      );
    }
  }

  process.stderr.write(
    `[verify] getChain returned ${chainArray.length} block(s); scanning for SET_INFO with matching metadata...\n`,
  );

  for (let i = 0; matchingCandidates.length === 0 && i < chainArray.length; i++) {
    const blk = chainArray[i];
    const blkJson = safeToJson(blk);
    const blkHash = pickHashString(blk, blkJson);
    checkedChainBlocksCount += 1;
    for (const cand of findSetInfoCandidates(blkJson, blkHash, expectedHashHex, i)) {
      matchingCandidates.push(cand);
    }
    if (matchingCandidates.length > 0) break;
  }

  const setInfoBlockFound = matchingCandidates.length > 0;
  const setInfoBlockHash = setInfoBlockFound ? matchingCandidates[0].block_hash : null;
  const temporalMetadata = setInfoBlockFound
    ? {
        chain_index: matchingCandidates[0].chain_index,
        block_height: matchingCandidates[0].block_height,
        timestamp: matchingCandidates[0].block_timestamp,
        chain_position: matchingCandidates[0].chain_index !== null
          ? `getChain_index_${matchingCandidates[0].chain_index}`
          : null,
        ordering_metadata_available:
          matchingCandidates[0].chain_index !== null ||
          matchingCandidates[0].block_height !== null ||
          matchingCandidates[0].block_timestamp !== null,
        limitation:
          "Temporal metadata is copied only when exposed by the Keeta SDK block object; payload inclusion is separate from temporal ordering proof.",
      }
    : {
        chain_index: null,
        block_height: null,
        timestamp: null,
        chain_position: null,
        ordering_metadata_available: false,
        limitation:
          "SET_INFO block was not located, so temporal metadata is unavailable.",
      };

  if (chainWalkLimitHit && !setInfoBlockFound) {
    warnings.push(
      `Chain walk limit ${maxChainBlocks} reached (chain length ${chainArray.length}); SET_INFO block was not located within scanned range.`,
    );
  }
  if (!setInfoBlockFound && payloadHashMatch) {
    failureReasons.push(
      "Account metadata payload hash matches but no SET_INFO block on the chain produced that metadata bytes. External/explorer confirmation is therefore not establishable from chain data alone right now.",
    );
  }
  if (!setInfoBlockFound && !payloadHashMatch && metadataFound) {
    failureReasons.push("SET_INFO block carrying the recorded payload was not found on the account chain.");
  }

  // --- decide verification_result + confidence with strict rules ---
  let verificationResult: VerificationResult;
  let confidence: Confidence;
  if (payloadHashMatch && setInfoBlockFound) {
    verificationResult = "PASS";
    confidence = "sdk_state_payload_hash_confirmed";
  } else if (payloadHashMatch && !setInfoBlockFound) {
    verificationResult = "WARN";
    confidence = "sdk_state_metadata_confirmed_block_missing";
  } else {
    verificationResult = "FAIL";
    confidence = "sdk_state_verification_failed";
  }

  const ts = new Date().toISOString().replace(/[:.]/g, "-");
  const receiptsDir = path.resolve(process.cwd(), "../runtime/keeta/anchor_receipts");
  fs.mkdirSync(receiptsDir, { recursive: true });
  const outputPath = path.resolve(receiptsDir, `${ts}_receipt.json`);
  const latestPath = path.resolve(receiptsDir, "anchor_receipt_latest.json");

  const receipt = {
    schema_version: SCHEMA_VERSION,
    project: "ANVIANTA",
    brand: "ANVIANTA",
    system: "ANVIANTA Proof Bundle Anchor Pipeline",
    account,
    network: "test",
    payload_hash: expectedPayloadHash,
    expected_payload_hash: expectedPayloadHash,
    computed_payload_hash: computedPayloadHash,
    payload_hash_match: payloadHashMatch,
    metadata_found: metadataFound,
    set_info_block_found: setInfoBlockFound,
    set_info_block_hash: setInfoBlockHash,
    temporal_metadata: temporalMetadata,
    matching_block_candidates: matchingCandidates,
    checked_chain_blocks_count: checkedChainBlocksCount,
    chain_length: chainArray.length,
    chain_walk_limit: maxChainBlocks,
    sdk_methods_used: sdkMethodsUsed,
    verification_result: verificationResult,
    confidence,
    failure_reasons: failureReasons,
    warnings,
    explorer_confirmed: false,
    created_at: new Date().toISOString(),
    source_payload_path: String(submit.payload_path ?? ""),
    source_submit_path: submitPath,
    methods,
  };

  fs.writeFileSync(outputPath, JSON.stringify(receipt, null, 2) + "\n", "utf-8");
  fs.writeFileSync(latestPath, JSON.stringify(receipt, null, 2) + "\n", "utf-8");
  process.stdout.write(
    `${JSON.stringify({
      status: "OK",
      output: outputPath,
      latest: latestPath,
      verification_result: receipt.verification_result,
      confidence: receipt.confidence,
      payload_hash_match: receipt.payload_hash_match,
      set_info_block_found: receipt.set_info_block_found,
      set_info_block_hash: receipt.set_info_block_hash,
    })}\n`,
  );
}

main()
  .then(() => {
    // The Keeta read-only Client keeps P2P/network handles open, so the
    // Node event loop never drains on its own. The receipt has already
    // been written and flushed above, so an explicit exit is safe and
    // prevents the Python launcher's subprocess.run from hanging forever.
    process.exit(0);
  })
  .catch((err: unknown) => {
    const msg = err instanceof Error ? err.message : String(err);
    process.stderr.write(`Keeta anchor receipt verification failed safely: ${msg}\n`);
    process.exit(1);
  });
