import { createHash } from "node:crypto";
import * as fs from "node:fs";
import * as path from "node:path";

type JsonObject = Record<string, unknown>;

type VerifyResult = {
  status: "PASS" | "FAIL";
  checked_counts: { commitments: number; reveals: number; audits: number };
  expected_counts: JsonObject;
  manifest_counts: JsonObject;
  failures: JsonObject[];
  warnings: string[];
};

function sha256Hex(data: string): string {
  return `sha256:${createHash("sha256").update(data, "utf8").digest("hex")}`;
}

function stableSort(value: unknown): unknown {
  if (Array.isArray(value)) return value.map((item) => stableSort(item));
  if (value && typeof value === "object") {
    const out: JsonObject = {};
    for (const key of Object.keys(value as JsonObject).sort()) {
      out[key] = stableSort((value as JsonObject)[key]);
    }
    return out;
  }
  return value;
}

function canonicalCompact(value: unknown): string {
  return JSON.stringify(stableSort(value));
}

function canonicalSortedWithSpaces(value: unknown): string {
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalSortedWithSpaces(item)).join(", ")}]`;
  }
  if (value && typeof value === "object") {
    const obj = value as JsonObject;
    const parts = Object.keys(obj)
      .sort()
      .map((key) => `${JSON.stringify(key)}: ${canonicalSortedWithSpaces(obj[key])}`);
    return `{${parts.join(", ")}}`;
  }
  return JSON.stringify(value);
}

function canonicalManifestHash(manifest: JsonObject): string {
  const payload = { ...manifest };
  delete payload.created_at;
  delete payload.bundle_hash;
  return sha256Hex(canonicalCompact(payload));
}

function readJson(filePath: string): JsonObject {
  return JSON.parse(fs.readFileSync(filePath, "utf8")) as JsonObject;
}

function readJsonl(filePath: string): JsonObject[] {
  if (!fs.existsSync(filePath)) return [];
  return fs
    .readFileSync(filePath, "utf8")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
    .map((line) => JSON.parse(line) as JsonObject);
}

function requireObjectField(obj: JsonObject, field: string, failures: JsonObject[]): unknown {
  if (!(field in obj)) {
    failures.push({ reason: "missing_manifest_field", field });
    return undefined;
  }
  return obj[field];
}

function commitPayloadHash(reveal: JsonObject): string {
  const decisionPayload = { ...(reveal.decision_payload as JsonObject) };
  delete decisionPayload.generated_at;
  delete decisionPayload.status;
  delete decisionPayload.signature;
  const payloadHash = sha256Hex(canonicalCompact(decisionPayload));
  const nonceHash = sha256Hex(String(reveal.nonce ?? ""));
  return sha256Hex(
    canonicalCompact({
      decision_payload_hash: payloadHash,
      nonce_hash: nonceHash,
    }),
  );
}

function revealPayloadHash(reveal: JsonObject): string {
  const decisionPayload = { ...(reveal.decision_payload as JsonObject) };
  delete decisionPayload.generated_at;
  delete decisionPayload.status;
  delete decisionPayload.signature;
  return sha256Hex(
    canonicalCompact(decisionPayload),
  );
}

function commitmentHashV2(commitment: JsonObject, payloadHash: string): string {
  const row = {
    agent_id: commitment.agent_id,
    public_key_id: commitment.public_key_id,
    round_id: commitment.round_id,
    context_window_id: commitment.context_window_id,
    commit_payload_hash: payloadHash,
    commit_deadline: commitment.commit_deadline,
    reveal_deadline: commitment.reveal_deadline,
  };
  return sha256Hex(canonicalCompact(row));
}

function commitmentHashLegacy(commitment: JsonObject, payloadHash: string): string {
  const row = {
    agent_id: commitment.agent_id,
    public_key_id: commitment.public_key_id,
    round_id: commitment.round_id,
    context_window_id: commitment.context_window_id,
    commit_payload_hash: payloadHash,
  };
  return sha256Hex(canonicalCompact(row));
}

function auditArtifactHash(audit: JsonObject): string {
  const row = { ...audit };
  delete row.generated_at;
  delete row.artifact_hash;
  return sha256Hex(canonicalCompact(row));
}

export function verifyPublicBundle(bundleDir: string): VerifyResult {
  const failures: JsonObject[] = [];
  const warnings: string[] = [];

  const manifestPath = path.join(bundleDir, "bundle_manifest.json");
  if (!fs.existsSync(manifestPath)) {
    return {
      status: "FAIL",
      checked_counts: { commitments: 0, reveals: 0, audits: 0 },
      expected_counts: {},
      manifest_counts: {},
      failures: [{ reason: "missing_manifest" }],
      warnings,
    };
  }

  const manifest = readJson(manifestPath);
  requireObjectField(manifest, "bundle_hash", failures);
  requireObjectField(manifest, "included_record_counts", failures);
  requireObjectField(manifest, "expected_record_counts", failures);
  requireObjectField(manifest, "source_artifact_hashes", failures);
  requireObjectField(manifest, "integrity_checks", failures);

  const commitments = readJsonl(path.join(bundleDir, "commitments.jsonl"));
  const reveals = readJsonl(path.join(bundleDir, "reveals.jsonl"));
  const audits = readJsonl(path.join(bundleDir, "commit_reveal_audits.jsonl"));
  const publicKeys = readJson(path.join(bundleDir, "public_keys.json"));

  const checkedCounts = { commitments: commitments.length, reveals: reveals.length, audits: audits.length };
  const manifestCounts = (manifest.included_record_counts as JsonObject) || {};
  const expectedCounts = (manifest.expected_record_counts as JsonObject) || {};

  const computedBundleHash = canonicalManifestHash(manifest);
  if (computedBundleHash !== manifest.bundle_hash) {
    failures.push({ reason: "bundle_hash_mismatch", expected: manifest.bundle_hash, actual: computedBundleHash });
  }

  const sourceHashes = (manifest.source_artifact_hashes as JsonObject) || {};
  const computedPublicKeysHash = sha256Hex(canonicalSortedWithSpaces(publicKeys));
  if (computedPublicKeysHash !== sourceHashes.public_keys) failures.push({ reason: "public_keys_hash_mismatch" });
  for (const field of ["commitments", "reveals", "audits"]) {
    const value = String(sourceHashes[field] ?? "");
    if (!/^sha256:[0-9a-f]{64}$/.test(value)) {
      failures.push({ reason: "invalid_source_sha256", field });
    }
  }

  for (const field of ["commitments", "reveals", "audits"]) {
    if (Number(manifestCounts[field]) !== checkedCounts[field as keyof typeof checkedCounts]) {
      failures.push({
        reason: "manifest_count_mismatch",
        field,
        manifest: manifestCounts[field],
        actual: checkedCounts[field as keyof typeof checkedCounts],
      });
    }
    if (
      expectedCounts[field] !== undefined &&
      Number(expectedCounts[field]) !== checkedCounts[field as keyof typeof checkedCounts]
    ) {
      failures.push({
        reason: "expected_count_mismatch",
        field,
        expected: expectedCounts[field],
        actual: checkedCounts[field as keyof typeof checkedCounts],
      });
    }
  }

  if (commitments.length === 0) failures.push({ reason: "empty_commitment_set" });
  if (reveals.length === 0) failures.push({ reason: "empty_reveal_set" });
  if (audits.length === 0) failures.push({ reason: "empty_audit_set" });
  if (commitments.length !== reveals.length || commitments.length !== audits.length) {
    failures.push({ reason: "count_parity_mismatch", counts: checkedCounts });
  }

  const commitmentById = new Map<string, JsonObject>();
  for (const row of commitments) {
    const id = String(row.commitment_id ?? "");
    if (commitmentById.has(id)) failures.push({ reason: "duplicate_commitment_ids", commitment_id: id });
    commitmentById.set(id, row);
  }
  const revealById = new Map<string, JsonObject>(reveals.map((r) => [String(r.commitment_id ?? ""), r]));
  const auditById = new Map<string, JsonObject>(audits.map((a) => [String(a.commitment_id ?? ""), a]));

  for (const id of revealById.keys()) if (!commitmentById.has(id)) failures.push({ reason: "orphan_reveal", commitment_id: id });
  for (const id of auditById.keys()) if (!commitmentById.has(id)) failures.push({ reason: "orphan_audit", commitment_id: id });

  for (const [commitmentId, commitment] of commitmentById.entries()) {
    const reveal = revealById.get(commitmentId);
    if (!reveal) {
      failures.push({ reason: "missing_reveal", commitment_id: commitmentId });
      continue;
    }
    const audit = auditById.get(commitmentId);
    if (!audit) {
      failures.push({ reason: "missing_audit", commitment_id: commitmentId });
      continue;
    }
    if (auditArtifactHash(audit) !== audit.artifact_hash) {
      failures.push({ reason: "tampered_audit_artifact", commitment_id: commitmentId });
    }
    if (String(audit.commitment_hash ?? "") !== String(commitment.commitment_hash ?? "")) {
      failures.push({ reason: "audit_commitment_hash_mismatch", commitment_id: commitmentId });
    }
  }

  const integrity = (manifest.integrity_checks as JsonObject) || {};
  const integrityExpected = (integrity.expected_vs_actual_counts as JsonObject) || {};
  const integrityActual = (integrityExpected.actual as JsonObject) || {};
  for (const field of ["commitments", "reveals", "audits"]) {
    if (integrityActual[field] !== undefined && Number(integrityActual[field]) !== checkedCounts[field as keyof typeof checkedCounts]) {
      failures.push({ reason: "canonicalization_or_integrity_drift", field, manifest_actual: integrityActual[field], verifier_actual: checkedCounts[field as keyof typeof checkedCounts] });
    }
  }

  return {
    status: failures.length === 0 ? "PASS" : "FAIL",
    checked_counts: checkedCounts,
    expected_counts: expectedCounts,
    manifest_counts: manifestCounts,
    failures,
    warnings,
  };
}

function main(): number {
  const bundleDir = process.argv[2];
  if (!bundleDir) {
    process.stderr.write("Usage: node second_public_bundle_verifier.js <bundle_dir>\n");
    return 2;
  }
  let resolved = path.resolve(bundleDir);
  if (!fs.existsSync(resolved)) {
    resolved = path.resolve(process.cwd(), "..", bundleDir);
  }
  const result = verifyPublicBundle(resolved);
  process.stdout.write(`${JSON.stringify(result)}\n`);
  return result.status === "PASS" ? 0 : 1;
}

if (require.main === module) {
  process.exit(main());
}
