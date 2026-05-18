#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const bundleDir = process.argv[2] ?? "artifacts/public_verifier_bundle";
const verifier = resolve(root, "keeta_bridge/dist/second_public_bundle_verifier.js");
const result = spawnSync(process.execPath, [verifier, bundleDir], {
  cwd: root,
  stdio: "inherit",
});

process.exit(result.status ?? 1);
