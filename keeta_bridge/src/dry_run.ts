import fs from "node:fs";
import path from "node:path";

import { buildBridgePayload, defaultAnchorPath, readAnchorEvent } from "./anchor_payload";

type DryRunArtifact = {
  schema_version: "agent_arena.keeta_bridge_dry_run.v1";
  status: "DRY_RUN_OK";
  dry_run_status: "DRY_RUN_OK";
  submit_status: "SUBMISSION_DISABLED_BY_DEFAULT";
  network: string;
  environment: string;
  bridge_payload: ReturnType<typeof buildBridgePayload>;
  bridge_payload_hash: string;
  source_anchor_path: string;
  output_json: string;
  output_report: string;
  generated_at: string;
  note: string;
};

function buildReport(out: DryRunArtifact): string {
  return [
    "# Keeta SDK Bridge Dry Run Report",
    "",
    `- Project: \`${out.bridge_payload.project}\``,
    `- Proof type: \`${out.bridge_payload.proof_type}\``,
    `- Network: \`${out.network}\``,
    `- Environment: \`${out.environment}\``,
    `- Bridge payload hash: \`${out.bridge_payload_hash}\``,
    `- Round manifest hash: \`${out.bridge_payload.round_manifest_hash}\``,
    `- Dry-run status: \`${out.dry_run_status}\``,
    `- Submit status: \`${out.submit_status}\``,
    "",
    "## Notes",
    "",
    "- SDK bridge present and dry-run validated.",
    "- Submission is disabled by default.",
    "- No blockchain writes were performed.",
  ].join("\n") + "\n";
}

export function runDryRun(anchorPath = defaultAnchorPath()): DryRunArtifact {
  const anchor = readAnchorEvent(anchorPath);
  const bridgePayload = buildBridgePayload(anchor);
  const runtimeDir = path.resolve(process.cwd(), "../runtime/keeta");
  const outJson = path.resolve(runtimeDir, "keeta_bridge_dry_run_v1.json");
  const outMd = path.resolve(runtimeDir, "keeta_bridge_dry_run_report.md");
  const out: DryRunArtifact = {
    schema_version: "agent_arena.keeta_bridge_dry_run.v1",
    status: "DRY_RUN_OK",
    dry_run_status: "DRY_RUN_OK",
    submit_status: "SUBMISSION_DISABLED_BY_DEFAULT",
    network: anchor.network,
    environment: anchor.environment,
    bridge_payload: bridgePayload,
    bridge_payload_hash: bridgePayload.payload_hash,
    source_anchor_path: anchorPath,
    output_json: outJson,
    output_report: outMd,
    generated_at: new Date().toISOString(),
    note: "SDK bridge present, submission disabled by default",
  };
  fs.mkdirSync(runtimeDir, { recursive: true });
  fs.writeFileSync(outJson, JSON.stringify(out, null, 2) + "\n", "utf-8");
  fs.writeFileSync(outMd, buildReport(out), "utf-8");
  return out;
}

if (require.main === module) {
  try {
    const result = runDryRun();
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(`Keeta bridge dry-run failed: ${message}\n`);
    process.exit(1);
  }
}
