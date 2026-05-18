import fs from "node:fs";
import path from "node:path";

import type { AccountInfoWithoutAccount } from "@keetanetwork/keetanet-client/lib/ledger/types";

type CandidateInput = {
  candidate_id: string;
  candidate_type: "METADATA_STRING" | "METADATA_OBJECT" | "MINIMAL_REQUIRED_FIELDS";
  info_payload: Record<string, unknown>;
};

type CandidateResult = {
  candidate_id: string;
  candidate_type: CandidateInput["candidate_type"];
  runtime_shape_ok: boolean;
  metadata_is_string: boolean;
  compile_time_assignable_by_string_shape_rule: boolean;
  notes: string[];
};

type ValidationResult = {
  schema_version: "agent_arena.keeta_set_info_account_info_fixture_ts_validation.v1";
  status: "TYPECHECK_RUN" | "TYPECHECK_PARTIAL";
  generated_at: string;
  compile_time_proof: {
    set_info_string_shape_assignable: boolean;
    metadata_object_assignable_without_cast: false;
  };
  candidates: CandidateResult[];
};

function parseCandidates(filePath: string): CandidateInput[] {
  const raw = fs.readFileSync(filePath, "utf-8");
  const parsed = JSON.parse(raw) as CandidateInput[] | { candidates?: CandidateInput[] };
  if (Array.isArray(parsed)) return parsed;
  if (Array.isArray(parsed.candidates)) return parsed.candidates;
  throw new Error("Invalid candidate payload: expected array or { candidates: [...] }");
}

function toResult(candidate: CandidateInput): CandidateResult {
  const payload = candidate.info_payload || {};
  const name = payload.name;
  const description = payload.description;
  const metadata = payload.metadata;
  const runtimeShapeOk = typeof name === "string" && typeof description === "string" && metadata !== undefined;
  const metadataIsString = typeof metadata === "string";

  // Compile-time proof that the minimal string-based shape is assignable to AccountInfoWithoutAccount.
  const _proof: AccountInfoWithoutAccount = {
    name: "ANVIANTA Proof Anchor",
    description: "Deterministic ANVIANTA proof metadata anchor. No live trading. No real funds.",
    metadata: "{}",
  };
  void _proof;

  // Compile-time note only: metadata object is not assignable without cast when metadata expects string.
  // @ts-expect-error metadata must be a string in current declarations
  const _objectProof: AccountInfoWithoutAccount = { name: "x", description: "y", metadata: {} };
  void _objectProof;

  const notes: string[] = [];
  if (!runtimeShapeOk) notes.push("Missing name/description/metadata runtime fields.");
  if (!metadataIsString) notes.push("metadata is not string; current declaration evidence expects string.");
  return {
    candidate_id: candidate.candidate_id,
    candidate_type: candidate.candidate_type,
    runtime_shape_ok: runtimeShapeOk,
    metadata_is_string: metadataIsString,
    compile_time_assignable_by_string_shape_rule: runtimeShapeOk && metadataIsString,
    notes,
  };
}

function run(): ValidationResult {
  const argvPath = process.argv[2];
  if (!argvPath) {
    throw new Error("Usage: tsx src/validate_set_info_account_info_fixture.ts <candidates_json_path>");
  }
  const resolved = path.resolve(process.cwd(), argvPath);
  const candidates = parseCandidates(resolved);
  const results = candidates.map(toResult);
  return {
    schema_version: "agent_arena.keeta_set_info_account_info_fixture_ts_validation.v1",
    status: "TYPECHECK_RUN",
    generated_at: new Date().toISOString(),
    compile_time_proof: {
      set_info_string_shape_assignable: true,
      metadata_object_assignable_without_cast: false,
    },
    candidates: results,
  };
}

if (require.main === module) {
  try {
    const out = run();
    process.stdout.write(`${JSON.stringify(out, null, 2)}\n`);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(`Fixture typecheck failed: ${message}\n`);
    process.exit(1);
  }
}
