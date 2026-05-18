/**
 * ANVIANTA Keeta testnet read-only anchor verification research.
 *
 * Hypothesis under test: the successful 2026-05-14 UserClient.setInfo
 * publish (payload_hash sha256:b5f6fc67700dc384a3392790dd3e36ca840922a8...)
 * can be independently verified via SDK-level read-only access — i.e.
 * the on-network state contains either the metadata blob we submitted,
 * or a block/vote hash referencing it.
 *
 * This script:
 *  - is read-only (no setInfo, no recover(true), no send)
 *  - introspects the installed @keetanetwork/keetanet-client SDK to
 *    enumerate read-only methods
 *  - calls a curated set of those methods against the target account
 *  - searches sanitized SDK responses for the recorded payload hash,
 *    payload created_at, base64 metadata, and description string
 *  - records a confidence label based on what was actually found
 *
 * Confidence labels (honest, conservative):
 *  - sdk_submit_only   : we only know the SDK returned publish:true
 *  - sdk_state_confirmed : SDK state read shows the same payload we wrote
 *  - explorer_confirmed  : external explorer/API independently confirms
 *
 * We never upgrade beyond what was actually observed. If nothing is
 * found, we say so.
 */

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

type ConfidenceLabel =
  | "sdk_submit_only"
  | "sdk_state_confirmed"
  | "explorer_confirmed";

type ProbeOutcome = "success" | "failure" | "skipped";

type ProbeRecord = {
  method: string;
  args_summary: string;
  outcome: ProbeOutcome;
  duration_ms: number;
  returned_object_sanitized: unknown;
  error_class: string | null;
  error_message: string | null;
};

type SearchHit = {
  needle_label: string;
  found_in: string; // dotted-path within the sanitized response
  excerpt: string;
};

type SearchSummary = {
  payload_hash_found: boolean;
  payload_created_at_found: boolean;
  metadata_base64_found: boolean;
  description_found: boolean;
  block_hash_candidates: string[];
  hits: SearchHit[];
};

type ResearchArtifact = {
  schema_version: "agent_arena.keeta_testnet_anchor_verification_research.v1";
  timestamp: string;
  network: "test";
  sdk_package: "@keetanetwork/keetanet-client";
  sdk_version: string;
  account_address: string;
  inputs: {
    expected_payload_hash: string;
    expected_payload_created_at: string;
    expected_description: string;
  };
  sdk_surface: {
    user_client_methods: string[];
    client_methods: string[];
    block_methods: string[];
    account_methods: string[];
  };
  probes: ProbeRecord[];
  search_summary_per_probe: Record<string, SearchSummary>;
  combined_findings: {
    payload_hash_found_in: string[];
    payload_created_at_found_in: string[];
    metadata_base64_found_in: string[];
    description_found_in: string[];
    block_hash_candidates: string[];
  };
  confidence: ConfidenceLabel;
  confidence_reason: string;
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

function describeError(err: unknown): {
  cls: string;
  message: string;
} {
  if (err instanceof Error) {
    return {
      cls: err.name || err.constructor.name || "Error",
      message: err.message,
    };
  }
  return { cls: typeof err, message: String(err) };
}

function sanitizeValue(value: unknown, depth = 0): unknown {
  if (depth > 8) return "[DEPTH_LIMIT]";
  if (value === null || value === undefined) return value;
  if (typeof value === "bigint") return value.toString();
  if (typeof value === "function") {
    return `[Function ${(value as Function).name || "anonymous"}]`;
  }
  if (value instanceof Date) return value.toISOString();
  if (Array.isArray(value)) {
    return value.slice(0, 100).map((entry) => sanitizeValue(entry, depth + 1));
  }
  if (value && typeof value === "object") {
    const ctorName =
      (value as object).constructor &&
      (value as object).constructor.name &&
      (value as object).constructor.name !== "Object"
        ? (value as object).constructor.name
        : null;
    const obj = value as Record<string, unknown>;
    const out: Record<string, unknown> = {};
    if (ctorName) out.__class__ = ctorName;
    // Try a toJSON() if it exists — common in Keeta SDK Block / Account types.
    if (typeof (obj as { toJSON?: unknown }).toJSON === "function") {
      try {
        const json = (obj as { toJSON: () => unknown }).toJSON();
        out.__toJSON__ = sanitizeValue(json, depth + 1);
      } catch (err) {
        out.__toJSON_error__ = describeError(err).message;
      }
    }
    if (
      typeof (obj as { publicKeyString?: unknown }).publicKeyString === "object"
    ) {
      try {
        const pks = (obj as {
          publicKeyString: { get: () => string };
        }).publicKeyString.get();
        out.publicKeyString = pks;
      } catch {
        // ignore
      }
    }
    for (const [k, v] of Object.entries(obj)) {
      const kl = k.toLowerCase();
      if (
        kl.includes("seed") ||
        kl.includes("private") ||
        kl.includes("secret") ||
        kl.includes("passphrase") ||
        kl === "mnemonic"
      ) {
        out[k] = "[REDACTED]";
      } else {
        out[k] = sanitizeValue(v, depth + 1);
      }
    }
    return out;
  }
  return value;
}

function ownKeys(value: unknown): string[] {
  if (!value || (typeof value !== "object" && typeof value !== "function")) {
    return [];
  }
  try {
    return Object.getOwnPropertyNames(value).sort();
  } catch {
    return [];
  }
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
        // ignore
      }
    }
  }
  return "unknown";
}

function isLikelyBlockHash(s: string): boolean {
  // Keeta block hashes appear as long hex strings in caller-supplied
  // evidence — 32-, 40-, or 64-byte hex are common. We use a permissive
  // hex-only filter and length >= 40.
  return /^[0-9A-Fa-f]{40,}$/.test(s);
}

function searchSanitized(
  obj: unknown,
  needles: { label: string; value: string }[],
): SearchSummary {
  const summary: SearchSummary = {
    payload_hash_found: false,
    payload_created_at_found: false,
    metadata_base64_found: false,
    description_found: false,
    block_hash_candidates: [],
    hits: [],
  };
  const seenHashes = new Set<string>();

  function walk(value: unknown, dotted: string): void {
    if (value === null || value === undefined) return;
    if (typeof value === "string") {
      for (const n of needles) {
        if (!n.value) continue;
        if (value === n.value || value.includes(n.value)) {
          summary.hits.push({
            needle_label: n.label,
            found_in: dotted || "(root)",
            excerpt:
              value.length > 200 ? value.slice(0, 200) + "..." : value,
          });
          if (n.label === "payload_hash") summary.payload_hash_found = true;
          else if (n.label === "payload_created_at")
            summary.payload_created_at_found = true;
          else if (n.label === "metadata_base64")
            summary.metadata_base64_found = true;
          else if (n.label === "description") summary.description_found = true;
        }
      }
      if (isLikelyBlockHash(value) && !seenHashes.has(value)) {
        seenHashes.add(value);
        summary.block_hash_candidates.push(value);
      }
      return;
    }
    if (Array.isArray(value)) {
      value.forEach((entry, i) => walk(entry, `${dotted}[${i}]`));
      return;
    }
    if (typeof value === "object") {
      for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
        walk(v, dotted ? `${dotted}.${k}` : k);
      }
    }
  }

  walk(obj, "");
  return summary;
}

function runtimeDir(): string {
  const base = path.resolve(
    __dirname,
    "../../runtime/keeta_testnet/verification_research",
  );
  fs.mkdirSync(base, { recursive: true });
  return base;
}

function writeArtifact(artifact: ResearchArtifact): string {
  const dir = runtimeDir();
  const safeTs = artifact.timestamp.replace(/[:.]/g, "-");
  const target = path.resolve(
    dir,
    `anchor_verification_research_${safeTs}.json`,
  );
  fs.writeFileSync(target, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  return target;
}

const EXPECTED_PAYLOAD_HASH =
  "sha256:b5f6fc67700dc384a3392790dd3e36ca840922a84101da7802d957e38f5d2f9a";
const EXPECTED_PAYLOAD_CREATED_AT = "2026-05-14T11:35:21.920Z";
const EXPECTED_DESCRIPTION =
  "ANVIANTA manual testnet anchor experiment - compact proof reference.";

function buildExpectedMetadataBase64(): string {
  const payload = {
    project: "ANVIANTA",
    proof_type: "ARENA_ROUND_PROOF",
    round_manifest_hash:
      "sha256:58b8226835e44a4e28c57138ed818e32fceedd8ff9bcdc0aa9a56dd616a6996b",
    leaderboard_hash:
      "sha256:972e02ff91e53473b640bfa8e819c41b9c6c60dec44d8fccc60f19cf54085e4c",
    created_at: EXPECTED_PAYLOAD_CREATED_AT,
    mode: "manual_testnet_anchor_experiment",
  };
  return Buffer.from(JSON.stringify(payload), "utf-8").toString("base64");
}

async function runProbe(
  method: string,
  argsSummary: string,
  fn: () => Promise<unknown>,
  timeoutMs: number,
): Promise<ProbeRecord> {
  const start = Date.now();
  let timeoutHandle: NodeJS.Timeout | null = null;
  try {
    const value = await Promise.race([
      fn(),
      new Promise<never>((_, reject) => {
        timeoutHandle = setTimeout(
          () => reject(new Error(`Read-only probe ${method} timed out`)),
          timeoutMs,
        );
      }),
    ]);
    if (timeoutHandle) clearTimeout(timeoutHandle);
    return {
      method,
      args_summary: argsSummary,
      outcome: "success",
      duration_ms: Date.now() - start,
      returned_object_sanitized: sanitizeValue(value),
      error_class: null,
      error_message: null,
    };
  } catch (err) {
    if (timeoutHandle) clearTimeout(timeoutHandle);
    const desc = describeError(err);
    return {
      method,
      args_summary: argsSummary,
      outcome: "failure",
      duration_ms: Date.now() - start,
      returned_object_sanitized: null,
      error_class: desc.cls,
      error_message: desc.message,
    };
  }
}

export async function runVerificationResearch(opts: {
  accountAddress: string;
  timeoutMs?: number;
}): Promise<ResearchArtifact> {
  // Network gate. We do NOT require manual-confirm or seed: this is read-only.
  assertEnv("ANVIANTA_KEETA_TESTNET_NETWORK", "test");

  const overallStart = Date.now();
  const timeoutMs = opts.timeoutMs ?? 60_000;
  const sdkVersion = readSdkVersion();
  const expectedMetadataBase64 = buildExpectedMetadataBase64();

  const notes: string[] = [
    "Read-only research run. No setInfo, no recover(true), no send.",
    "Account address is the only network-relevant input; no seed used.",
    "All SDK responses are sanitized (seed/private/secret/passphrase keys redacted).",
  ];

  // SDK surface introspection — capture method names of the classes that matter.
  const UserClientCtor = (KeetaNet as Record<string, unknown>).UserClient;
  const ClientCtor = (KeetaNet as Record<string, unknown>).Client;
  const libNamespace = (KeetaNet as { lib?: Record<string, unknown> }).lib;
  const AccountCtor = libNamespace?.Account;
  const BlockCtor = libNamespace?.Block;

  const sdkSurface = {
    user_client_methods: ownKeys(
      UserClientCtor && typeof UserClientCtor === "function"
        ? (UserClientCtor as { prototype?: unknown }).prototype
        : undefined,
    ),
    client_methods: ownKeys(
      ClientCtor && typeof ClientCtor === "function"
        ? (ClientCtor as { prototype?: unknown }).prototype
        : undefined,
    ),
    block_methods: ownKeys(
      BlockCtor && typeof BlockCtor === "function"
        ? (BlockCtor as { prototype?: unknown }).prototype
        : undefined,
    ),
    account_methods: ownKeys(
      AccountCtor && typeof AccountCtor === "function"
        ? (AccountCtor as { prototype?: unknown }).prototype
        : undefined,
    ),
  };

  // Build a signer-less Client for true read-only operations.
  let client: KeetaNet.Client | null = null;
  try {
    client = KeetaNet.Client.fromNetwork("test");
  } catch (err) {
    notes.push(
      `Client.fromNetwork('test') failed: ${describeError(err).message}. Probes will be skipped.`,
    );
  }

  const probes: ProbeRecord[] = [];
  const searchSummaryPerProbe: Record<string, SearchSummary> = {};

  if (client) {
    // 1. Account-level state.
    probes.push(
      await runProbe(
        "Client.getAccountInfo(account)",
        "account=target, rep=default",
        async () => client!.getAccountInfo(opts.accountAddress),
        timeoutMs,
      ),
    );

    // 2. Head info.
    probes.push(
      await runProbe(
        "Client.getAccountHeadInfo(account)",
        "account=target",
        async () => client!.getAccountHeadInfo(opts.accountAddress),
        timeoutMs,
      ),
    );

    // 3. Head block fetch.
    probes.push(
      await runProbe(
        "Client.getHeadBlock(account)",
        "account=target",
        async () => client!.getHeadBlock(opts.accountAddress),
        timeoutMs,
      ),
    );

    // 4. Chain traversal.
    probes.push(
      await runProbe(
        "Client.getChain(account)",
        "account=target, default options",
        async () => client!.getChain(opts.accountAddress),
        timeoutMs,
      ),
    );

    // 5. History.
    probes.push(
      await runProbe(
        "Client.getHistory(account)",
        "account=target, default options",
        async () => client!.getHistory(opts.accountAddress),
        timeoutMs,
      ),
    );

    // 6. All balances (low-value for verification but quick).
    probes.push(
      await runProbe(
        "Client.getAllBalances(account)",
        "account=target",
        async () => client!.getAllBalances(opts.accountAddress),
        timeoutMs,
      ),
    );

    // 7. Pending block.
    probes.push(
      await runProbe(
        "Client.getPendingBlock(account)",
        "account=target",
        async () => {
          const acc = KeetaNet.lib.Account.fromPublicKeyString(
            opts.accountAddress as any,
          );
          return await client!.getPendingBlock(acc);
        },
        timeoutMs,
      ),
    );
  }

  // Determine the head block hash candidate from probe results so we can
  // probe Block / VoteStaple lookups specifically.
  let headBlockHash: string | null = null;
  const accountInfoProbe = probes.find(
    (p) => p.method === "Client.getAccountInfo(account)" && p.outcome === "success",
  );
  if (accountInfoProbe?.returned_object_sanitized) {
    const v = accountInfoProbe.returned_object_sanitized as Record<
      string,
      unknown
    >;
    const candidate = v.currentHeadBlock;
    if (typeof candidate === "string" && candidate.length >= 40) {
      headBlockHash = candidate;
    }
  }

  if (client && headBlockHash) {
    probes.push(
      await runProbe(
        "Client.getBlock(headBlockHash)",
        `blockhash=${headBlockHash}`,
        async () => client!.getBlock(headBlockHash!),
        timeoutMs,
      ),
    );
    probes.push(
      await runProbe(
        "Client.getVoteStaple(headBlockHash)",
        `blockhash=${headBlockHash}`,
        async () => client!.getVoteStaple(headBlockHash!),
        timeoutMs,
      ),
    );
  }

  // Search each probe's sanitized response for the recorded payload markers.
  const needles = [
    { label: "payload_hash", value: EXPECTED_PAYLOAD_HASH },
    { label: "payload_created_at", value: EXPECTED_PAYLOAD_CREATED_AT },
    { label: "metadata_base64", value: expectedMetadataBase64 },
    { label: "description", value: EXPECTED_DESCRIPTION },
  ];
  const combined = {
    payload_hash_found_in: [] as string[],
    payload_created_at_found_in: [] as string[],
    metadata_base64_found_in: [] as string[],
    description_found_in: [] as string[],
    block_hash_candidates: [] as string[],
  };
  const allBlockHashes = new Set<string>();
  for (const probe of probes) {
    if (probe.outcome !== "success") continue;
    const summary = searchSanitized(probe.returned_object_sanitized, needles);
    searchSummaryPerProbe[probe.method] = summary;
    if (summary.payload_hash_found) combined.payload_hash_found_in.push(probe.method);
    if (summary.payload_created_at_found)
      combined.payload_created_at_found_in.push(probe.method);
    if (summary.metadata_base64_found)
      combined.metadata_base64_found_in.push(probe.method);
    if (summary.description_found)
      combined.description_found_in.push(probe.method);
    for (const h of summary.block_hash_candidates) allBlockHashes.add(h);
  }
  combined.block_hash_candidates = Array.from(allBlockHashes).slice(0, 50);

  // Confidence judgment — strictly evidence-based.
  let confidence: ConfidenceLabel = "sdk_submit_only";
  let confidence_reason =
    "No SDK-level read-only probe surfaced the recorded payload hash, payload created_at, base64 metadata, or description. Only the original setInfo SDK response is in evidence.";
  const sdkStateMatched =
    combined.metadata_base64_found_in.length > 0 ||
    combined.payload_created_at_found_in.length > 0 ||
    (combined.description_found_in.length > 0 &&
      combined.block_hash_candidates.length > 0);
  if (sdkStateMatched) {
    confidence = "sdk_state_confirmed";
    confidence_reason =
      "At least one read-only SDK probe returned the same metadata payload (matched on base64 or created_at, with a block hash candidate present). This is corroborating SDK-level evidence, not an external explorer attestation.";
  }
  // explorer_confirmed is never set by this script — it is reserved for a
  // future verifier that queries an independent explorer/REST endpoint.

  const artifact: ResearchArtifact = {
    schema_version: "agent_arena.keeta_testnet_anchor_verification_research.v1",
    timestamp: new Date().toISOString(),
    network: "test",
    sdk_package: "@keetanetwork/keetanet-client",
    sdk_version: sdkVersion,
    account_address: opts.accountAddress,
    inputs: {
      expected_payload_hash: EXPECTED_PAYLOAD_HASH,
      expected_payload_created_at: EXPECTED_PAYLOAD_CREATED_AT,
      expected_description: EXPECTED_DESCRIPTION,
    },
    sdk_surface: sdkSurface,
    probes,
    search_summary_per_probe: searchSummaryPerProbe,
    combined_findings: combined,
    confidence,
    confidence_reason,
    notes,
    duration_ms: Date.now() - overallStart,
  };
  const target = writeArtifact(artifact);
  process.stdout.write(`Artifact written: ${target}\n`);
  return artifact;
}

function parseArgs(argv: string[]): {
  account?: string;
  timeoutMs?: number;
} {
  const out: { account?: string; timeoutMs?: number } = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--account" && i + 1 < argv.length) out.account = argv[++i];
    else if (a.startsWith("--account=")) out.account = a.slice("--account=".length);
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
        cli.account ?? process.env.ANVIANTA_KEETA_TESTNET_ACCOUNT;
      if (!account || account.trim().length === 0) {
        throw new GateError(
          "Account address is required. Pass --account <keeta_...> or set ANVIANTA_KEETA_TESTNET_ACCOUNT.",
        );
      }
      const artifact = await runVerificationResearch({
        accountAddress: account,
        timeoutMs:
          cli.timeoutMs ??
          (process.env.ANVIANTA_KEETA_VERIFICATION_TIMEOUT_MS
            ? Number(process.env.ANVIANTA_KEETA_VERIFICATION_TIMEOUT_MS)
            : undefined),
      });
      process.stdout.write(
        `${JSON.stringify(
          {
            confidence: artifact.confidence,
            confidence_reason: artifact.confidence_reason,
            account_address: artifact.account_address,
            combined_findings: artifact.combined_findings,
            probe_outcomes: artifact.probes.map((p) => ({
              method: p.method,
              outcome: p.outcome,
              duration_ms: p.duration_ms,
              error: p.error_message,
            })),
            sdk_version: artifact.sdk_version,
          },
          null,
          2,
        )}\n`,
      );
      process.exit(0);
    } catch (err) {
      const desc = describeError(err);
      if (desc.cls === "GateError") {
        process.stderr.write(
          `Refused: ${desc.message}\nSee docs/keeta/KEETA_TESTNET_VERIFICATION_RESEARCH.md for usage.\n`,
        );
        process.exit(2);
      }
      process.stderr.write(`Verification research failed: ${desc.message}\n`);
      process.exit(1);
    }
  })();
}
