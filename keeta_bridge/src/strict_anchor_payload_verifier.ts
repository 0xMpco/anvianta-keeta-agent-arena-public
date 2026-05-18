/**
 * ANVIANTA Keeta testnet strict anchor payload verifier (read-only).
 *
 * Proves on-network equality between the recorded ANVIANTA payload and the
 * metadata blob currently published for the target account, using only
 * read-only @keetanetwork/keetanet-client SDK methods.
 *
 * Read-only invariants enforced by this file:
 *   - no setInfo
 *   - no recover(true)
 *   - no send
 *   - no seed required or used
 *
 * Hashing strategy (no re-canonicalization ambiguity):
 *   The recorded payload_hash was produced by hashing the exact UTF-8
 *   bytes of JSON.stringify(payload), then base64-encoding those same
 *   bytes into info.metadata. Therefore we recompute
 *     sha256(base64_decode(info.metadata))
 *   and compare it byte-for-byte to the recorded hash. We do NOT
 *   JSON.parse-then-re-stringify before hashing, which would risk key
 *   ordering drift.
 */

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

const SCHEMA_VERSION =
  "agent_arena.keeta_testnet_strict_anchor_payload_verifier.v1";

const DEFAULT_ACCOUNT =
  "keeta_aab7zr2jncyh7fdbbu3yszg7552h5lbtf6xa7w4vmm3y2v3cplccdmyujlligry";
const DEFAULT_EXPECTED_PAYLOAD_HASH =
  "sha256:b5f6fc67700dc384a3392790dd3e36ca840922a84101da7802d957e38f5d2f9a";
const DEFAULT_EXPECTED_SET_INFO_BLOCK_HASH =
  "56A0D4558C0722A179C3278B8B42765A4542A3358499464171A5D0D07D708CC6";

const EXPECTED_FIELDS = {
  project: "ANVIANTA",
  proof_type: "ARENA_ROUND_PROOF",
  created_at: "2026-05-14T11:35:21.920Z",
  mode: "manual_testnet_anchor_experiment",
} as const;

type FieldKey = keyof typeof EXPECTED_FIELDS;

type Confidence =
  | "sdk_state_payload_hash_confirmed"
  | "sdk_state_payload_hash_mismatch"
  | "sdk_state_payload_hash_unavailable";

type MethodRecord = {
  method: string;
  outcome: "success" | "failure";
  duration_ms: number;
  error_class: string | null;
  error_message: string | null;
};

type FieldMatch = {
  field: FieldKey;
  expected: string;
  actual: string | null;
  match: boolean;
};

type StrictArtifact = {
  schema_version: typeof SCHEMA_VERSION;
  timestamp: string;
  account: string;
  network: "test";
  sdk_package: "@keetanetwork/keetanet-client";
  sdk_version: string;
  expected_payload_hash: string;
  computed_payload_hash: string | null;
  payload_hash_match: boolean;
  decoded_payload: Record<string, unknown> | null;
  expected_fields_match: boolean;
  expected_field_results: FieldMatch[];
  set_info_block_hash: string;
  set_info_block_found: boolean;
  set_info_block_found_via: string[];
  methods_used: MethodRecord[];
  confidence: Confidence;
  limitations: string[];
  allowed_claim: string | null;
  not_allowed_claims: string[];
  notes: string[];
  duration_ms: number;
};

class GateError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "GateError";
  }
}

function assertEnv(name: string, expected?: string): string {
  const value = process.env[name];
  if (!value || value.trim().length === 0) {
    throw new GateError(`Missing required environment variable: ${name}`);
  }
  if (expected && value !== expected) {
    throw new GateError(
      `Invalid ${name}. Expected '${expected}', got '${value}'.`,
    );
  }
  return value;
}

function describeError(err: unknown): { cls: string; message: string } {
  if (err instanceof Error) {
    return {
      cls: err.name || err.constructor.name || "Error",
      message: err.message,
    };
  }
  return { cls: typeof err, message: String(err) };
}

function readSdkVersion(): string {
  const candidates = [
    path.resolve(
      __dirname,
      "../node_modules/@keetanetwork/keetanet-client/package.json",
    ),
    path.resolve(
      process.cwd(),
      "node_modules/@keetanetwork/keetanet-client/package.json",
    ),
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) {
      try {
        const pkg = JSON.parse(fs.readFileSync(p, "utf-8")) as Record<
          string,
          unknown
        >;
        if (typeof pkg.version === "string") return pkg.version;
      } catch {
        // ignore parse errors
      }
    }
  }
  return "unknown";
}

function sha256Hex(bytes: Buffer): string {
  return crypto.createHash("sha256").update(bytes).digest("hex");
}

async function runMethod<T>(
  label: string,
  fn: () => Promise<T>,
  timeoutMs: number,
  methods: MethodRecord[],
): Promise<T | null> {
  const start = Date.now();
  let timer: NodeJS.Timeout | null = null;
  try {
    const result = await Promise.race<T>([
      fn(),
      new Promise<T>((_, reject) => {
        timer = setTimeout(
          () => reject(new Error(`${label} timed out after ${timeoutMs}ms`)),
          timeoutMs,
        );
      }),
    ]);
    if (timer) clearTimeout(timer);
    methods.push({
      method: label,
      outcome: "success",
      duration_ms: Date.now() - start,
      error_class: null,
      error_message: null,
    });
    return result;
  } catch (err) {
    if (timer) clearTimeout(timer);
    const desc = describeError(err);
    methods.push({
      method: label,
      outcome: "failure",
      duration_ms: Date.now() - start,
      error_class: desc.cls,
      error_message: desc.message,
    });
    return null;
  }
}

function pickStringHash(obj: unknown): string | null {
  if (!obj || typeof obj !== "object") return null;
  // Try `Block.toJSON().$hash` directly.
  const fromJson = (obj as { toJSON?: () => unknown }).toJSON;
  if (typeof fromJson === "function") {
    try {
      const json = fromJson.call(obj) as Record<string, unknown>;
      const hv = json.$hash ?? json.hash;
      if (typeof hv === "string") return hv;
    } catch {
      // ignore
    }
  }
  // Fall back to BlockHash-like fields.
  const candidate =
    (obj as { hash?: unknown }).hash ??
    (obj as { $hash?: unknown }).$hash;
  if (candidate && typeof (candidate as { toString?: () => string }).toString === "function") {
    const s = (candidate as { toString: () => string }).toString();
    if (typeof s === "string" && /^[0-9A-Fa-f]{40,}$/.test(s)) return s;
  }
  return null;
}

function decodePayload(
  metadataBase64: string,
): {
  decoded_bytes: Buffer;
  decoded_string: string;
  decoded_json: Record<string, unknown> | null;
  parse_error: string | null;
} {
  let decodedBytes: Buffer;
  try {
    decodedBytes = Buffer.from(metadataBase64, "base64");
  } catch (err) {
    return {
      decoded_bytes: Buffer.alloc(0),
      decoded_string: "",
      decoded_json: null,
      parse_error: `base64 decode failed: ${describeError(err).message}`,
    };
  }
  const decodedString = decodedBytes.toString("utf-8");
  let decodedJson: Record<string, unknown> | null = null;
  let parseError: string | null = null;
  try {
    const parsed = JSON.parse(decodedString);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      decodedJson = parsed as Record<string, unknown>;
    } else {
      parseError = "decoded metadata is not a JSON object";
    }
  } catch (err) {
    parseError = `JSON parse failed: ${describeError(err).message}`;
  }
  return {
    decoded_bytes: decodedBytes,
    decoded_string: decodedString,
    decoded_json: decodedJson,
    parse_error: parseError,
  };
}

function compareFields(
  decoded: Record<string, unknown> | null,
): { all_match: boolean; results: FieldMatch[] } {
  const results: FieldMatch[] = [];
  let allMatch = true;
  for (const key of Object.keys(EXPECTED_FIELDS) as FieldKey[]) {
    const expected = EXPECTED_FIELDS[key];
    const actualRaw = decoded ? (decoded as Record<string, unknown>)[key] : undefined;
    const actual = typeof actualRaw === "string" ? actualRaw : null;
    const match = actual === expected;
    if (!match) allMatch = false;
    results.push({ field: key, expected, actual, match });
  }
  return { all_match: allMatch, results };
}

function runtimeDir(): string {
  const dir = path.resolve(
    __dirname,
    "../../runtime/keeta_testnet/strict_anchor_verifier",
  );
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}

function writeArtifact(artifact: StrictArtifact): string {
  const dir = runtimeDir();
  const safeTs = artifact.timestamp.replace(/[:.]/g, "-");
  const target = path.resolve(
    dir,
    `strict_anchor_payload_verifier_${safeTs}.json`,
  );
  fs.writeFileSync(target, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  return target;
}

export type RunOptions = {
  accountAddress: string;
  expectedPayloadHash: string;
  expectedSetInfoBlockHash: string;
  timeoutMs?: number;
};

export async function runStrictVerification(
  opts: RunOptions,
): Promise<StrictArtifact> {
  assertEnv("ANVIANTA_KEETA_TESTNET_NETWORK", "test");
  const overallStart = Date.now();
  const timeoutMs = opts.timeoutMs ?? 60_000;
  const sdkVersion = readSdkVersion();
  const methods: MethodRecord[] = [];
  const notes: string[] = [
    "Read-only verifier. No setInfo, no recover(true), no send.",
    "Hashing uses sha256(base64_decode(info.metadata)); no re-canonicalization is performed.",
  ];

  let client: KeetaNet.Client | null = null;
  try {
    client = KeetaNet.Client.fromNetwork("test");
    methods.push({
      method: "Client.fromNetwork('test')",
      outcome: "success",
      duration_ms: 0,
      error_class: null,
      error_message: null,
    });
  } catch (err) {
    const desc = describeError(err);
    methods.push({
      method: "Client.fromNetwork('test')",
      outcome: "failure",
      duration_ms: 0,
      error_class: desc.cls,
      error_message: desc.message,
    });
  }

  let accountInfo: Awaited<
    ReturnType<KeetaNet.Client["getAccountInfo"]>
  > | null = null;
  if (client) {
    accountInfo = await runMethod(
      "Client.getAccountInfo(account)",
      () => client!.getAccountInfo(opts.accountAddress),
      timeoutMs,
      methods,
    );
  }

  const expectedHashHex = opts.expectedPayloadHash.startsWith("sha256:")
    ? opts.expectedPayloadHash.slice("sha256:".length)
    : opts.expectedPayloadHash;

  let metadataBase64: string | null = null;
  if (
    accountInfo &&
    typeof accountInfo === "object" &&
    accountInfo.info &&
    typeof (accountInfo.info as Record<string, unknown>).metadata === "string"
  ) {
    metadataBase64 = (accountInfo.info as Record<string, unknown>).metadata as string;
  }

  let computedHashHex: string | null = null;
  let decodedPayload: Record<string, unknown> | null = null;
  let decodedString: string = "";
  if (metadataBase64) {
    const decoded = decodePayload(metadataBase64);
    if (decoded.parse_error) {
      notes.push(`Decoded metadata parse note: ${decoded.parse_error}`);
    }
    decodedPayload = decoded.decoded_json;
    decodedString = decoded.decoded_string;
    computedHashHex = sha256Hex(decoded.decoded_bytes);
  } else {
    notes.push(
      "Could not read info.metadata from getAccountInfo result; skipping hash check.",
    );
  }

  const payloadHashMatch =
    computedHashHex !== null &&
    computedHashHex.toLowerCase() === expectedHashHex.toLowerCase();
  const computedHashFull =
    computedHashHex === null ? null : `sha256:${computedHashHex.toLowerCase()}`;

  const fieldCmp = compareFields(decodedPayload);

  let setInfoBlockFound = false;
  const setInfoBlockFoundVia: string[] = [];

  if (client) {
    // Direct lookup by hash.
    const directBlock = await runMethod(
      "Client.getBlock(setInfoBlockHash)",
      () => client!.getBlock(opts.expectedSetInfoBlockHash),
      timeoutMs,
      methods,
    );
    if (directBlock) {
      const directHash = pickStringHash(directBlock);
      if (
        directHash &&
        directHash.toUpperCase() ===
          opts.expectedSetInfoBlockHash.toUpperCase()
      ) {
        setInfoBlockFound = true;
        setInfoBlockFoundVia.push("Client.getBlock(setInfoBlockHash)");
      }
    }

    // Cross-check via chain traversal.
    const chainBlocks = await runMethod(
      "Client.getChain(account)",
      () => client!.getChain(opts.accountAddress),
      timeoutMs,
      methods,
    );
    if (Array.isArray(chainBlocks)) {
      const target = opts.expectedSetInfoBlockHash.toUpperCase();
      for (const blk of chainBlocks) {
        const h = pickStringHash(blk);
        if (h && h.toUpperCase() === target) {
          setInfoBlockFound = true;
          if (!setInfoBlockFoundVia.includes("Client.getChain(account)")) {
            setInfoBlockFoundVia.push("Client.getChain(account)");
          }
          break;
        }
      }
    }
  }

  const allPass =
    payloadHashMatch && fieldCmp.all_match && setInfoBlockFound;
  let confidence: Confidence;
  if (computedHashHex === null) {
    confidence = "sdk_state_payload_hash_unavailable";
  } else if (allPass) {
    confidence = "sdk_state_payload_hash_confirmed";
  } else {
    confidence = "sdk_state_payload_hash_mismatch";
  }

  const limitations: string[] = [
    "SDK-state evidence only; not explorer-confirmed.",
    "Not independently verified by a third party.",
    "Not a mainnet claim.",
    "Network state may evolve; this artifact is a point-in-time snapshot.",
  ];

  const allowedClaim =
    confidence === "sdk_state_payload_hash_confirmed"
      ? `ANVIANTA has SDK-state payload-hash confirmation that its Keeta testnet \`setInfo\` metadata equals the recorded payload hash and is reachable through SET_INFO block hash \`${opts.expectedSetInfoBlockHash}\`; explorer-level confirmation remains pending.`
      : null;

  const notAllowedClaims: string[] = [
    "Mainnet readiness.",
    "Production settlement.",
    "Independent third-party verification.",
    "Explorer-confirmed anchor.",
  ];

  if (!payloadHashMatch && computedHashHex !== null) {
    notes.push(
      `Payload hash mismatch: expected ${expectedHashHex.toLowerCase()}, computed ${computedHashHex.toLowerCase()}. Decoded string length=${decodedString.length}.`,
    );
  }
  if (!fieldCmp.all_match && decodedPayload) {
    const mismatched = fieldCmp.results
      .filter((r) => !r.match)
      .map((r) => r.field);
    notes.push(
      `Expected-field mismatches: ${mismatched.join(", ") || "n/a"}.`,
    );
  }
  if (!setInfoBlockFound && client) {
    notes.push(
      `SET_INFO block hash ${opts.expectedSetInfoBlockHash} was not found via getBlock or getChain.`,
    );
  }

  const artifact: StrictArtifact = {
    schema_version: SCHEMA_VERSION,
    timestamp: new Date().toISOString(),
    account: opts.accountAddress,
    network: "test",
    sdk_package: "@keetanetwork/keetanet-client",
    sdk_version: sdkVersion,
    expected_payload_hash: opts.expectedPayloadHash,
    computed_payload_hash: computedHashFull,
    payload_hash_match: payloadHashMatch,
    decoded_payload: decodedPayload,
    expected_fields_match: fieldCmp.all_match,
    expected_field_results: fieldCmp.results,
    set_info_block_hash: opts.expectedSetInfoBlockHash,
    set_info_block_found: setInfoBlockFound,
    set_info_block_found_via: setInfoBlockFoundVia,
    methods_used: methods,
    confidence,
    limitations,
    allowed_claim: allowedClaim,
    not_allowed_claims: notAllowedClaims,
    notes,
    duration_ms: Date.now() - overallStart,
  };

  const target = writeArtifact(artifact);
  process.stdout.write(`Artifact written: ${target}\n`);
  return artifact;
}

function parseArgs(argv: string[]): {
  account?: string;
  expectedHash?: string;
  expectedBlockHash?: string;
  timeoutMs?: number;
} {
  const out: {
    account?: string;
    expectedHash?: string;
    expectedBlockHash?: string;
    timeoutMs?: number;
  } = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--account" && i + 1 < argv.length) out.account = argv[++i];
    else if (a.startsWith("--account=")) out.account = a.slice("--account=".length);
    else if (a === "--expected-payload-hash" && i + 1 < argv.length)
      out.expectedHash = argv[++i];
    else if (a.startsWith("--expected-payload-hash="))
      out.expectedHash = a.slice("--expected-payload-hash=".length);
    else if (a === "--expected-block-hash" && i + 1 < argv.length)
      out.expectedBlockHash = argv[++i];
    else if (a.startsWith("--expected-block-hash="))
      out.expectedBlockHash = a.slice("--expected-block-hash=".length);
    else if (a === "--timeout-ms" && i + 1 < argv.length)
      out.timeoutMs = Number(argv[++i]);
    else if (a.startsWith("--timeout-ms="))
      out.timeoutMs = Number(a.slice("--timeout-ms=".length));
  }
  return out;
}

if (require.main === module) {
  (async () => {
    try {
      const cli = parseArgs(process.argv.slice(2));
      const account =
        cli.account ??
        process.env.ANVIANTA_KEETA_TESTNET_ACCOUNT ??
        DEFAULT_ACCOUNT;
      const expectedHash =
        cli.expectedHash ??
        process.env.ANVIANTA_KEETA_EXPECTED_PAYLOAD_HASH ??
        DEFAULT_EXPECTED_PAYLOAD_HASH;
      const expectedBlockHash =
        cli.expectedBlockHash ??
        process.env.ANVIANTA_KEETA_EXPECTED_SET_INFO_BLOCK_HASH ??
        DEFAULT_EXPECTED_SET_INFO_BLOCK_HASH;
      const timeoutMs =
        cli.timeoutMs ??
        (process.env.ANVIANTA_KEETA_VERIFICATION_TIMEOUT_MS
          ? Number(process.env.ANVIANTA_KEETA_VERIFICATION_TIMEOUT_MS)
          : undefined);
      const artifact = await runStrictVerification({
        accountAddress: account,
        expectedPayloadHash: expectedHash,
        expectedSetInfoBlockHash: expectedBlockHash,
        timeoutMs,
      });
      process.stdout.write(
        `${JSON.stringify(
          {
            confidence: artifact.confidence,
            payload_hash_match: artifact.payload_hash_match,
            expected_fields_match: artifact.expected_fields_match,
            set_info_block_found: artifact.set_info_block_found,
            set_info_block_found_via: artifact.set_info_block_found_via,
            expected_payload_hash: artifact.expected_payload_hash,
            computed_payload_hash: artifact.computed_payload_hash,
            allowed_claim: artifact.allowed_claim,
          },
          null,
          2,
        )}\n`,
      );
      process.exit(
        artifact.confidence === "sdk_state_payload_hash_confirmed" ? 0 : 1,
      );
    } catch (err) {
      const desc = describeError(err);
      if (desc.cls === "GateError") {
        process.stderr.write(`Refused: ${desc.message}\n`);
        process.exit(2);
      }
      process.stderr.write(`Strict verifier failed: ${desc.message}\n`);
      process.exit(1);
    }
  })();
}
