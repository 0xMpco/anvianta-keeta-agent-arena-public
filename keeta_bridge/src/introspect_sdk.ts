import fs from "node:fs";
import path from "node:path";

import * as KeetaNet from "@keetanetwork/keetanet-client";

type IntrospectionArtifact = {
  schema_version: "agent_arena.keeta_sdk_introspection.v1";
  status: "INTROSPECTION_OK" | "INTROSPECTION_PARTIAL";
  sdk_package: "@keetanetwork/keetanet-client";
  sdk_version: string;
  generated_at: string;
  top_level_keys: string[];
  user_client_static_keys: string[];
  user_client_prototype_keys: string[];
  builder_class_static_keys: string[];
  builder_class_prototype_keys: string[];
  builder_instance_keys: string[];
  builder_instance_prototype_keys: string[];
  supports_send_transaction_pattern: boolean;
  supports_metadata_set_info: boolean;
  supports_publish_builder: boolean;
  supports_compute_builder_blocks: boolean;
  supports_generic_anchor_method: boolean;
  generic_anchor_method_selected: "UserClient.setInfo(metadata)" | null;
  limitations: string[];
  output_json: string;
  output_report: string;
};

function readSdkVersion(): string {
  const pkgPath = path.resolve(process.cwd(), "node_modules/@keetanetwork/keetanet-client/package.json");
  if (!fs.existsSync(pkgPath)) {
    return "unknown";
  }
  const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf-8")) as Record<string, unknown>;
  return typeof pkg.version === "string" ? pkg.version : "unknown";
}

function ownKeys(value: unknown): string[] {
  if (!value || (typeof value !== "object" && typeof value !== "function")) {
    return [];
  }
  return Object.getOwnPropertyNames(value).sort();
}

function buildReport(artifact: IntrospectionArtifact): string {
  const lines = [
    "# Keeta SDK Introspection Report",
    "",
    `- SDK package: \`${artifact.sdk_package}\``,
    `- SDK version: \`${artifact.sdk_version}\``,
    `- Introspection status: \`${artifact.status}\``,
    `- Supports send transaction pattern: \`${artifact.supports_send_transaction_pattern}\``,
    `- Supports metadata setInfo: \`${artifact.supports_metadata_set_info}\``,
    `- Supports publishBuilder: \`${artifact.supports_publish_builder}\``,
    `- Supports computeBuilderBlocks: \`${artifact.supports_compute_builder_blocks}\``,
    `- Generic anchor-capable method found: \`${artifact.supports_generic_anchor_method}\``,
    `- Selected method: \`${artifact.generic_anchor_method_selected}\``,
    "",
    "## Top-Level Export Keys",
    "",
    artifact.top_level_keys.length ? artifact.top_level_keys.map((k) => `- \`${k}\``).join("\n") : "- none",
    "",
    "## UserClient Prototype Keys (sample)",
    "",
    artifact.user_client_prototype_keys.length
      ? artifact.user_client_prototype_keys.slice(0, 40).map((k) => `- \`${k}\``).join("\n")
      : "- none",
    "",
    "## Builder Prototype Keys (sample)",
    "",
    artifact.builder_class_prototype_keys.length
      ? artifact.builder_class_prototype_keys.slice(0, 40).map((k) => `- \`${k}\``).join("\n")
      : "- none",
    "",
    "## Notes",
    "",
  ];
  if (artifact.limitations.length === 0) {
    lines.push("- No limitations encountered during local introspection.");
  } else {
    for (const limitation of artifact.limitations) {
      lines.push(`- ${limitation}`);
    }
  }
  return lines.join("\n") + "\n";
}

export function runIntrospection(): IntrospectionArtifact {
  const runtimeDir = path.resolve(process.cwd(), "../runtime/keeta");
  const outJson = path.resolve(runtimeDir, "keeta_sdk_introspection_v1.json");
  const outReport = path.resolve(runtimeDir, "keeta_sdk_introspection_report.md");
  const limitations: string[] = [];

  const topLevelKeys = ownKeys(KeetaNet);
  const userClientClass = (KeetaNet as Record<string, unknown>).UserClient;
  const userClientStaticKeys = ownKeys(userClientClass);
  const userClientPrototypeKeys = ownKeys(
    userClientClass && typeof userClientClass === "function" ? (userClientClass as { prototype?: unknown }).prototype : undefined,
  );

  const builderClass = (userClientClass as { Builder?: unknown } | undefined)?.Builder;
  const builderClassStaticKeys = ownKeys(builderClass);
  const builderClassPrototypeKeys = ownKeys(
    builderClass && typeof builderClass === "function" ? (builderClass as { prototype?: unknown }).prototype : undefined,
  );

  let builderInstanceKeys: string[] = [];
  let builderInstancePrototypeKeys: string[] = [];

  if (!userClientClass || typeof userClientClass !== "function") {
    limitations.push("UserClient export is not available for runtime introspection.");
  } else {
    limitations.push(
      "Skipped client.initBuilder() runtime probe to avoid network/signer requirements in offline deterministic introspection mode.",
    );
  }

  const supportsSend = userClientPrototypeKeys.includes("send");
  const supportsSetInfo = userClientPrototypeKeys.includes("setInfo");
  const supportsPublishBuilder = userClientPrototypeKeys.includes("publishBuilder");
  const supportsComputeBuilder = userClientPrototypeKeys.includes("computeBuilderBlocks");
  const supportsGenericAnchor = supportsSetInfo;

  const artifact: IntrospectionArtifact = {
    schema_version: "agent_arena.keeta_sdk_introspection.v1",
    status: limitations.length > 0 ? "INTROSPECTION_PARTIAL" : "INTROSPECTION_OK",
    sdk_package: "@keetanetwork/keetanet-client",
    sdk_version: readSdkVersion(),
    generated_at: new Date().toISOString(),
    top_level_keys: topLevelKeys,
    user_client_static_keys: userClientStaticKeys,
    user_client_prototype_keys: userClientPrototypeKeys,
    builder_class_static_keys: builderClassStaticKeys,
    builder_class_prototype_keys: builderClassPrototypeKeys,
    builder_instance_keys: builderInstanceKeys,
    builder_instance_prototype_keys: builderInstancePrototypeKeys,
    supports_send_transaction_pattern: supportsSend && supportsPublishBuilder,
    supports_metadata_set_info: supportsSetInfo,
    supports_publish_builder: supportsPublishBuilder,
    supports_compute_builder_blocks: supportsComputeBuilder,
    supports_generic_anchor_method: supportsGenericAnchor,
    generic_anchor_method_selected: supportsGenericAnchor ? "UserClient.setInfo(metadata)" : null,
    limitations,
    output_json: outJson,
    output_report: outReport,
  };

  fs.mkdirSync(runtimeDir, { recursive: true });
  fs.writeFileSync(outJson, JSON.stringify(artifact, null, 2) + "\n", "utf-8");
  fs.writeFileSync(outReport, buildReport(artifact), "utf-8");
  return artifact;
}

if (require.main === module) {
  try {
    const artifact = runIntrospection();
    process.stdout.write(`${JSON.stringify(artifact, null, 2)}\n`);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(`Keeta SDK introspection failed: ${message}\n`);
    process.exit(1);
  }
}
