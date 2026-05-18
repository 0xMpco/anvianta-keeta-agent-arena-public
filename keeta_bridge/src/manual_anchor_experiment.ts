/**
 * ANVIANTA Keeta testnet manual anchor experiment.
 *
 * Isolated, manually-gated experiment script that exercises the official
 * @keetanetwork/keetanet-client SDK on testnet only. It records exactly
 * what each path returns (success / failure / timeout) without faking
 * outcomes. See docs/keeta/KEETA_TESTNET_MANUAL_ANCHOR_EXPERIMENT.md
 * for the operator guide.
 */

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

type ExperimentMode =
  | "status-only"
  | "recover-false"
  | "recover-true"
  | "set-info"
  | "recover-then-set-info"
  | "fresh-client-set-info";

const ALL_MODES: ExperimentMode[] = [
  "status-only",
  "recover-false",
  "recover-true",
  "set-info",
  "recover-then-set-info",
  "fresh-client-set-info",
];

type Outcome = "success" | "failure" | "timeout" | "skipped";

type SdkCallRecord = {
  method: string;
  args_summary: string;
  outcome: Outcome;
  duration_ms: number;
  returned_object_sanitized: Record<string, unknown> | null;
  tx_hash: string | null;
  block_id: string | null;
  error_class: string | null;
  error_message: string | null;
  error_stack: string | null;
};

type ExperimentArtifact = {
  schema_version: "agent_arena.keeta_testnet_manual_anchor_experiment.v1";
  timestamp: string;
  mode: ExperimentMode;
  network: "test";
  account_address: string | null;
  payload: Record<string, unknown>;
  payload_hash: string;
  sdk_package: "@keetanetwork/keetanet-client";
  sdk_version: string;
  timeout_ms: number;
  outcome: Outcome;
  sdk_calls: SdkCallRecord[];
  next_recommended_action: string;
  notes: string[];
  duration_ms: number;
};

const MANUAL_CONFIRM_EXPECTED =
  "I_UNDERSTAND_THIS_SUBMITS_TO_KEETA_TESTNET";

// Keeta SDK constraint (mirrored from upstream regex):
//   /^[\w!"#$%&'()*+,\-./:;?@\\^_‘~:; ]*$/
// We must reject any character outside this set BEFORE calling setInfo,
// otherwise the SDK throws "description does not fit proper format" after
// already incrementing internal block state.
const KEETA_ACCOUNT_INFO_DESCRIPTION_RE =
  /^[\w!"#$%&'()*+,\-./:;?@\\^_‘~:; ]*$/;
const ACCOUNT_INFO_DESCRIPTION_MAX_LEN = 250;

export const CANONICAL_SET_INFO_NAME = "ANVIANTA";
export const CANONICAL_SET_INFO_DESCRIPTION =
  "ANVIANTA manual testnet anchor experiment - compact proof reference.";

export type MetadataValidationResult =
  | { ok: true }
  | { ok: false; error_class: "MetadataValidationError"; reason: string };

export function validateAccountInfoForKeeta(info: {
  name: string;
  description: string;
  metadata: string;
}): MetadataValidationResult {
  if (typeof info.description !== "string") {
    return {
      ok: false,
      error_class: "MetadataValidationError",
      reason: "description must be a string",
    };
  }
  if (info.description.length > ACCOUNT_INFO_DESCRIPTION_MAX_LEN) {
    return {
      ok: false,
      error_class: "MetadataValidationError",
      reason: `description length ${info.description.length} exceeds max ${ACCOUNT_INFO_DESCRIPTION_MAX_LEN}`,
    };
  }
  if (!KEETA_ACCOUNT_INFO_DESCRIPTION_RE.test(info.description)) {
    const offenders: string[] = [];
    for (const ch of info.description) {
      if (!KEETA_ACCOUNT_INFO_DESCRIPTION_RE.test(ch)) {
        const codePoint = ch.codePointAt(0);
        const repr =
          codePoint !== undefined
            ? `U+${codePoint.toString(16).toUpperCase().padStart(4, "0")}`
            : "?";
        if (!offenders.includes(repr)) offenders.push(repr);
      }
    }
    return {
      ok: false,
      error_class: "MetadataValidationError",
      reason: `description contains characters outside the Keeta allowed set (offending code points: ${offenders.join(", ")})`,
    };
  }
  return { ok: true };
}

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

function validateSeed(seed: string): string {
  if (!/^[0-9a-fA-F]{64}$/.test(seed)) {
    throw new GateError(
      "ANVIANTA_KEETA_SEED must be exactly 64 hexadecimal characters with no 0x prefix.",
    );
  }
  return seed.toLowerCase();
}

function parseMode(raw: string | undefined): ExperimentMode {
  if (!raw) {
    throw new GateError(
      `Missing --mode argument. Supported: ${ALL_MODES.join(", ")}.`,
    );
  }
  const normalized = raw.trim().toLowerCase();
  if (!ALL_MODES.includes(normalized as ExperimentMode)) {
    throw new GateError(
      `Unknown --mode='${raw}'. Supported: ${ALL_MODES.join(", ")}.`,
    );
  }
  return normalized as ExperimentMode;
}

function parseArgs(argv: string[]): { mode?: string; timeoutMs?: number } {
  const out: { mode?: string; timeoutMs?: number } = {};
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === "--mode" && i + 1 < argv.length) {
      out.mode = argv[++i];
    } else if (arg.startsWith("--mode=")) {
      out.mode = arg.slice("--mode=".length);
    } else if (arg === "--timeout-ms" && i + 1 < argv.length) {
      out.timeoutMs = Number(argv[++i]);
    } else if (arg.startsWith("--timeout-ms=")) {
      out.timeoutMs = Number(arg.slice("--timeout-ms=".length));
    }
  }
  return out;
}

function resolveTimeoutMs(cliMs: number | undefined): number {
  const envRaw = process.env.ANVIANTA_KEETA_MANUAL_EXPERIMENT_TIMEOUT_MS;
  let envMs: number | undefined;
  if (typeof envRaw === "string" && envRaw.trim().length > 0) {
    const parsed = Number(envRaw);
    if (Number.isFinite(parsed)) {
      envMs = parsed;
    }
  }
  const candidate: number = cliMs ?? envMs ?? 180_000;
  if (
    !Number.isFinite(candidate) ||
    candidate <= 0 ||
    candidate > 30 * 60 * 1000
  ) {
    throw new GateError(
      "Invalid timeout. Provide a positive number of milliseconds, at most 30 minutes.",
    );
  }
  return Math.floor(candidate);
}

function sanitizeValue(value: unknown, depth = 0): unknown {
  if (depth > 6) {
    return "[DEPTH_LIMIT]";
  }
  if (value === null || value === undefined) {
    return value;
  }
  if (typeof value === "bigint") {
    return value.toString();
  }
  if (typeof value === "function") {
    return `[Function ${(value as Function).name || "anonymous"}]`;
  }
  if (Array.isArray(value)) {
    return value.slice(0, 50).map((entry) => sanitizeValue(entry, depth + 1));
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      const keyLower = k.toLowerCase();
      if (
        keyLower.includes("seed") ||
        keyLower.includes("private") ||
        keyLower.includes("secret") ||
        keyLower.includes("passphrase") ||
        keyLower === "mnemonic"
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

function extractTxHash(
  response: Record<string, unknown> | null,
): { tx_hash: string | null; block_id: string | null } {
  if (!response) {
    return { tx_hash: null, block_id: null };
  }
  const voteStaple = response.voteStaple as Record<string, unknown> | undefined;
  const voteHashCandidate =
    (voteStaple?.hash as string | undefined) ??
    (voteStaple?.voteHash as string | undefined) ??
    (voteStaple?.id as string | undefined);
  const txHash =
    typeof voteHashCandidate === "string" && voteHashCandidate.trim().length > 0
      ? voteHashCandidate
      : null;

  let blockId: string | null = null;
  const blocks = (voteStaple?.blocks ?? response.blocks) as unknown;
  if (Array.isArray(blocks) && blocks.length > 0) {
    const first = blocks[0] as Record<string, unknown> | undefined;
    if (first && typeof first === "object") {
      const candidate =
        (first.hash as string | undefined) ??
        (first.id as string | undefined) ??
        (first.blockHash as string | undefined);
      if (typeof candidate === "string" && candidate.trim().length > 0) {
        blockId = candidate;
      }
    }
    if (!blockId) {
      const canonical = JSON.stringify(sanitizeValue(blocks));
      blockId = `sha256:${crypto
        .createHash("sha256")
        .update(canonical, "utf-8")
        .digest("hex")}`;
    }
  }
  return { tx_hash: txHash, block_id: blockId };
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
  for (const pkgPath of candidates) {
    if (fs.existsSync(pkgPath)) {
      try {
        const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf-8")) as Record<
          string,
          unknown
        >;
        if (typeof pkg.version === "string") {
          return pkg.version;
        }
      } catch {
        // ignore parse errors
      }
    }
  }
  return "unknown";
}

function deterministicHash(input: string): string {
  return crypto.createHash("sha256").update(input, "utf-8").digest("hex");
}

function buildPayload(): {
  payload: Record<string, unknown>;
  payloadHash: string;
} {
  const fixedSeedStringRound =
    "ANVIANTA::ROUND_MANIFEST::manual_testnet_anchor_experiment::v1";
  const fixedSeedStringLeaderboard =
    "ANVIANTA::LEADERBOARD::manual_testnet_anchor_experiment::v1";
  const roundHash = deterministicHash(fixedSeedStringRound);
  const leaderboardHash = deterministicHash(fixedSeedStringLeaderboard);
  const payload: Record<string, unknown> = {
    project: "ANVIANTA",
    proof_type: "ARENA_ROUND_PROOF",
    round_manifest_hash: `sha256:${roundHash}`,
    leaderboard_hash: `sha256:${leaderboardHash}`,
    created_at: new Date().toISOString(),
    mode: "manual_testnet_anchor_experiment",
  };
  const canonical = JSON.stringify(payload);
  const payloadHash = `sha256:${deterministicHash(canonical)}`;
  return { payload, payloadHash };
}

function payloadToMetadata(payload: Record<string, unknown>): string {
  return Buffer.from(JSON.stringify(payload), "utf-8").toString("base64");
}

function withTimeout<T>(
  label: string,
  promise: Promise<T>,
  timeoutMs: number,
): Promise<{ value: T; timedOut: false } | { value: null; timedOut: true }> {
  return new Promise((resolve, reject) => {
    let settled = false;
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      resolve({ value: null, timedOut: true });
    }, timeoutMs);
    promise.then(
      (value) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        resolve({ value, timedOut: false });
      },
      (err) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        reject(err);
      },
    );
    void label;
  });
}

function describeError(err: unknown): {
  cls: string;
  message: string;
  stack: string | null;
} {
  if (err instanceof Error) {
    return {
      cls: err.name || err.constructor.name || "Error",
      message: err.message,
      stack: err.stack ?? null,
    };
  }
  return {
    cls: typeof err,
    message: String(err),
    stack: null,
  };
}

type SdkCallContext = {
  method: string;
  argsSummary: string;
  fn: () => Promise<unknown>;
  timeoutMs: number;
};

async function runSdkCall(
  ctx: SdkCallContext,
): Promise<SdkCallRecord> {
  const start = Date.now();
  const record: SdkCallRecord = {
    method: ctx.method,
    args_summary: ctx.argsSummary,
    outcome: "failure",
    duration_ms: 0,
    returned_object_sanitized: null,
    tx_hash: null,
    block_id: null,
    error_class: null,
    error_message: null,
    error_stack: null,
  };
  try {
    const result = await withTimeout(ctx.method, ctx.fn(), ctx.timeoutMs);
    record.duration_ms = Date.now() - start;
    if (result.timedOut) {
      record.outcome = "timeout";
      record.error_class = "TimeoutError";
      record.error_message = `Call ${ctx.method} did not complete within ${ctx.timeoutMs}ms.`;
      return record;
    }
    const sanitized = sanitizeValue(result.value) as
      | Record<string, unknown>
      | null;
    record.returned_object_sanitized = sanitized;
    const { tx_hash, block_id } = extractTxHash(sanitized);
    record.tx_hash = tx_hash;
    record.block_id = block_id;
    record.outcome = "success";
    return record;
  } catch (err) {
    record.duration_ms = Date.now() - start;
    const desc = describeError(err);
    record.outcome = "failure";
    record.error_class = desc.cls;
    record.error_message = desc.message;
    record.error_stack = desc.stack;
    return record;
  }
}

function determineOutcome(records: SdkCallRecord[]): Outcome {
  if (records.length === 0) {
    return "skipped";
  }
  for (const rec of records) {
    if (rec.outcome === "failure") return "failure";
    if (rec.outcome === "timeout") return "timeout";
  }
  return "success";
}

function recommendation(
  mode: ExperimentMode,
  records: SdkCallRecord[],
): string {
  const outcome = determineOutcome(records);
  if (outcome === "success") {
    if (mode === "status-only") {
      return "Status-only run succeeded. Safe to attempt recover-false or recover-true next.";
    }
    if (mode.startsWith("recover")) {
      return "Recover returned without error. Inspect raw_response_sanitized: if voteStaple was published with a hash, proceed to a fresh set-info attempt; if null, no pending staple existed.";
    }
    if (mode === "set-info" || mode === "fresh-client-set-info") {
      return "setInfo returned without error. Verify tx_hash/block_id in raw_response_sanitized to confirm the anchor block was actually published.";
    }
    return "Run succeeded. Verify returned object for real tx/block reference before claiming an anchor.";
  }
  if (outcome === "timeout") {
    return "SDK call timed out. Do NOT retry blindly. Wait, then run recover-false to inspect state, then recover-true with a longer timeout.";
  }
  const lastFailure = records.find(
    (r) => r.outcome === "failure" && r.error_message,
  );
  if (lastFailure?.error_message?.includes("NETWORK_CONSENSUS_VOTE_CONFLICT")) {
    return "NETWORK_CONSENSUS_VOTE_CONFLICT observed. The Discord guidance applies: attempt recover-true to complete the prior vote-staple before any further submit.";
  }
  if (lastFailure?.error_message) {
    return `Failure: ${lastFailure.error_class}. Inspect error_message before retrying. Do not assume the anchor was published.`;
  }
  return "No SDK calls executed. Re-run with a valid mode.";
}

function runtimeDir(): string {
  const base = path.resolve(
    __dirname,
    "../../runtime/keeta_testnet/manual_anchor_experiments",
  );
  fs.mkdirSync(base, { recursive: true });
  return base;
}

function writeArtifact(artifact: ExperimentArtifact): string {
  const dir = runtimeDir();
  const safeTs = artifact.timestamp.replace(/[:.]/g, "-");
  const filename = `manual_anchor_experiment_${safeTs}_${artifact.mode}.json`;
  const target = path.resolve(dir, filename);
  fs.writeFileSync(target, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  return target;
}

function newUserClient(seed: string): {
  client: KeetaNet.UserClient;
  account: ReturnType<typeof KeetaNet.lib.Account.fromSeed>;
  address: string;
} {
  const signer = KeetaNet.lib.Account.fromSeed(seed, 0);
  const client = KeetaNet.UserClient.fromNetwork("test", signer);
  const address = signer.publicKeyString.get();
  return { client, account: signer, address };
}

export async function runExperiment(opts: {
  mode: ExperimentMode;
  timeoutMs: number;
}): Promise<ExperimentArtifact> {
  // Gates
  assertEnv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "1");
  assertEnv("ANVIANTA_KEETA_TESTNET_NETWORK", "test");
  assertEnv("ANVIANTA_KEETA_MANUAL_CONFIRM", MANUAL_CONFIRM_EXPECTED);
  const seed = validateSeed(assertEnv("ANVIANTA_KEETA_SEED"));

  const overallStart = Date.now();
  const { payload, payloadHash } = buildPayload();
  const sdkVersion = readSdkVersion();
  const notes: string[] = [
    "Manual testnet anchor experiment. Testnet only.",
    "Seed/private key never persisted to artifacts.",
    "Outcomes reflect exactly what the SDK returned — no simulated success.",
  ];

  let address: string | null = null;
  let client: KeetaNet.UserClient | null = null;
  const sdkCalls: SdkCallRecord[] = [];

  try {
    const init = newUserClient(seed);
    client = init.client;
    address = init.address;
  } catch (err) {
    const desc = describeError(err);
    sdkCalls.push({
      method: "UserClient.fromNetwork",
      args_summary: "network=test, signer=from_seed",
      outcome: "failure",
      duration_ms: Date.now() - overallStart,
      returned_object_sanitized: null,
      tx_hash: null,
      block_id: null,
      error_class: desc.cls,
      error_message: desc.message,
      error_stack: desc.stack,
    });
  }

  const metadataBase64 = payloadToMetadata(payload);
  const accountInfo = {
    name: CANONICAL_SET_INFO_NAME,
    description: CANONICAL_SET_INFO_DESCRIPTION,
    metadata: metadataBase64,
  };
  const metadataValidation = validateAccountInfoForKeeta(accountInfo);
  const metadataValid = metadataValidation.ok === true;
  if (!metadataValid) {
    notes.push(
      `Metadata validation failed locally before any SDK call: ${metadataValidation.reason}`,
    );
  }

  function pushMetadataValidationFailure(method: string): void {
    const reason =
      metadataValidation.ok === true
        ? "ok"
        : metadataValidation.reason;
    sdkCalls.push({
      method,
      args_summary: "skipped: local metadata validation failed",
      outcome: "failure",
      duration_ms: 0,
      returned_object_sanitized: null,
      tx_hash: null,
      block_id: null,
      error_class: "MetadataValidationError",
      error_message: `Refused to call ${method}: ${reason}`,
      error_stack: null,
    });
  }

  if (client && address) {
    const hasSetInfo = typeof (client as { setInfo?: unknown }).setInfo === "function";
    const hasRecover = typeof (client as { recover?: unknown }).recover === "function";

    switch (opts.mode) {
      case "status-only": {
        sdkCalls.push(
          await runSdkCall({
            method: "UserClient.state()",
            argsSummary: "self",
            fn: async () => client!.state(),
            timeoutMs: opts.timeoutMs,
          }),
        );
        notes.push(
          `SDK capability snapshot: setInfo=${hasSetInfo}, recover=${hasRecover}, sdk_version=${sdkVersion}.`,
        );
        break;
      }
      case "recover-false": {
        if (!hasRecover) {
          notes.push("UserClient.recover is not available in this SDK build.");
          break;
        }
        sdkCalls.push(
          await runSdkCall({
            method: "UserClient.recover(false)",
            argsSummary: "publish=false",
            fn: async () => client!.recover(false),
            timeoutMs: opts.timeoutMs,
          }),
        );
        break;
      }
      case "recover-true": {
        if (!hasRecover) {
          notes.push("UserClient.recover is not available in this SDK build.");
          break;
        }
        sdkCalls.push(
          await runSdkCall({
            method: "UserClient.recover(true)",
            argsSummary: "publish=true",
            fn: async () => client!.recover(true),
            timeoutMs: opts.timeoutMs,
          }),
        );
        break;
      }
      case "set-info": {
        if (!hasSetInfo) {
          notes.push("UserClient.setInfo is not available in this SDK build.");
          break;
        }
        if (!metadataValid) {
          pushMetadataValidationFailure("UserClient.setInfo(metadata)");
          break;
        }
        sdkCalls.push(
          await runSdkCall({
            method: "UserClient.setInfo(metadata)",
            argsSummary: "info.metadata=base64(payload)",
            fn: async () => client!.setInfo(accountInfo),
            timeoutMs: opts.timeoutMs,
          }),
        );
        break;
      }
      case "recover-then-set-info": {
        if (hasRecover) {
          sdkCalls.push(
            await runSdkCall({
              method: "UserClient.recover(true)",
              argsSummary: "publish=true (pre-setInfo)",
              fn: async () => client!.recover(true),
              timeoutMs: opts.timeoutMs,
            }),
          );
        } else {
          notes.push("UserClient.recover not available; skipping recover step.");
        }
        const lastOutcome = sdkCalls[sdkCalls.length - 1]?.outcome;
        if (lastOutcome === "failure" || lastOutcome === "timeout") {
          notes.push(
            "Skipped setInfo because the prior recover did not complete cleanly.",
          );
          break;
        }
        if (!hasSetInfo) {
          notes.push("UserClient.setInfo not available; skipping setInfo step.");
          break;
        }
        if (!metadataValid) {
          pushMetadataValidationFailure(
            "UserClient.setInfo(metadata) [after recover]",
          );
          break;
        }
        sdkCalls.push(
          await runSdkCall({
            method: "UserClient.setInfo(metadata)",
            argsSummary: "info.metadata=base64(payload), after recover",
            fn: async () => client!.setInfo(accountInfo),
            timeoutMs: opts.timeoutMs,
          }),
        );
        break;
      }
      case "fresh-client-set-info": {
        let fresh: KeetaNet.UserClient | null = null;
        try {
          fresh = newUserClient(seed).client;
        } catch (err) {
          const desc = describeError(err);
          sdkCalls.push({
            method: "UserClient.fromNetwork (fresh)",
            args_summary: "network=test, signer=from_seed",
            outcome: "failure",
            duration_ms: 0,
            returned_object_sanitized: null,
            tx_hash: null,
            block_id: null,
            error_class: desc.cls,
            error_message: desc.message,
            error_stack: desc.stack,
          });
          break;
        }
        const freshHasSetInfo =
          typeof (fresh as { setInfo?: unknown }).setInfo === "function";
        if (!freshHasSetInfo) {
          notes.push(
            "Fresh UserClient does not expose setInfo in this SDK build.",
          );
          break;
        }
        if (!metadataValid) {
          pushMetadataValidationFailure(
            "UserClient.setInfo(metadata) [fresh client]",
          );
          break;
        }
        sdkCalls.push(
          await runSdkCall({
            method: "UserClient.setInfo(metadata) [fresh client]",
            argsSummary: "info.metadata=base64(payload), fresh client",
            fn: async () => fresh!.setInfo(accountInfo),
            timeoutMs: opts.timeoutMs,
          }),
        );
        break;
      }
    }
  }

  const artifact: ExperimentArtifact = {
    schema_version: "agent_arena.keeta_testnet_manual_anchor_experiment.v1",
    timestamp: new Date().toISOString(),
    mode: opts.mode,
    network: "test",
    account_address: address,
    payload,
    payload_hash: payloadHash,
    sdk_package: "@keetanetwork/keetanet-client",
    sdk_version: sdkVersion,
    timeout_ms: opts.timeoutMs,
    outcome: determineOutcome(sdkCalls),
    sdk_calls: sdkCalls,
    next_recommended_action: recommendation(opts.mode, sdkCalls),
    notes,
    duration_ms: Date.now() - overallStart,
  };

  const target = writeArtifact(artifact);
  process.stdout.write(`Artifact written: ${target}\n`);
  return artifact;
}

if (require.main === module) {
  (async () => {
    try {
      const cli = parseArgs(process.argv.slice(2));
      const mode = parseMode(cli.mode ?? process.env.ANVIANTA_KEETA_MANUAL_EXPERIMENT_MODE);
      const timeoutMs = resolveTimeoutMs(cli.timeoutMs);
      const artifact = await runExperiment({ mode, timeoutMs });
      process.stdout.write(
        `${JSON.stringify(
          {
            mode: artifact.mode,
            outcome: artifact.outcome,
            payload_hash: artifact.payload_hash,
            account_address: artifact.account_address,
            sdk_version: artifact.sdk_version,
            next_recommended_action: artifact.next_recommended_action,
            sdk_calls: artifact.sdk_calls.map((c) => ({
              method: c.method,
              outcome: c.outcome,
              duration_ms: c.duration_ms,
              tx_hash: c.tx_hash,
              block_id: c.block_id,
              error_class: c.error_class,
              error_message: c.error_message,
            })),
          },
          null,
          2,
        )}\n`,
      );
      // Always exit 0 on a recorded run; non-zero only on gate refusal.
      process.exit(0);
    } catch (err) {
      const desc = describeError(err);
      if (desc.cls === "GateError") {
        process.stderr.write(
          `Refused: ${desc.message}\nSee docs/keeta/KEETA_TESTNET_MANUAL_ANCHOR_EXPERIMENT.md for required env vars and modes.\n`,
        );
        process.exit(2);
      }
      process.stderr.write(`Manual anchor experiment failed: ${desc.message}\n`);
      process.exit(1);
    }
  })();
}
