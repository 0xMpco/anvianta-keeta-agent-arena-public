"use strict";
/**
 * KROK 254 — Independent TypeScript Ed25519 Signature Verifier
 *
 * Independently verifies Ed25519 signatures in the public verifier bundle.
 * Uses Node.js built-in crypto only — no Python call, no shell-out, no mutation.
 *
 * Status semantics:
 *   PASS         — signed records found and all signatures verified
 *   WARN         — no signed records found (legacy demo bundle); cannot verify
 *   FAIL         — signed records found but one or more signatures invalid
 *   NOT_APPLICABLE — bundle has no signature fields at all
 */
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.verifySignatures = verifySignatures;
const node_crypto_1 = require("node:crypto");
const fs = __importStar(require("node:fs"));
const path = __importStar(require("node:path"));
function nowISO() {
    return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}
function sha256Hex(data) {
    return `sha256:${(0, node_crypto_1.createHash)("sha256").update(data, "utf8").digest("hex")}`;
}
function stableSort(value) {
    if (Array.isArray(value))
        return value.map((v) => stableSort(v));
    if (value !== null && typeof value === "object") {
        const obj = value;
        const out = {};
        for (const key of Object.keys(obj).sort())
            out[key] = stableSort(obj[key]);
        return out;
    }
    return value;
}
function canonicalJson(value) {
    return JSON.stringify(stableSort(value));
}
function readJsonl(filePath) {
    if (!fs.existsSync(filePath))
        return [];
    return fs
        .readFileSync(filePath, "utf8")
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter((l) => l.length > 0)
        .map((l) => JSON.parse(l));
}
function readJson(filePath) {
    if (!fs.existsSync(filePath))
        return null;
    try {
        return JSON.parse(fs.readFileSync(filePath, "utf8"));
    }
    catch {
        return null;
    }
}
/**
 * Attempt to verify one Ed25519 signature.
 * Returns true on success, false on failure.
 * Throws if the public key format is unrecognised.
 */
function verifyEd25519(publicKeyBase64, signatureBase64, canonicalPayload) {
    const pubKeyDer = Buffer.from(publicKeyBase64, "base64");
    const sig = Buffer.from(signatureBase64, "base64");
    // Node crypto expects the public key as a KeyObject or DER/PEM
    // Ed25519 public keys in the registry are 32-byte raw keys (no DER header).
    // We prepend the SubjectPublicKeyInfo prefix for Ed25519: 30 2a 30 05 06 03 2b 65 70 03 21 00
    const DER_PREFIX = Buffer.from("302a300506032b657003210000", "hex");
    // The last byte of prefix is 00 (bit string padding), then 32-byte key
    // Standard DER prefix for Ed25519 pub key is exactly:
    // 30 2a  (SEQUENCE, 42 bytes)
    //   30 05 (SEQUENCE, 5 bytes)
    //     06 03 2b 65 70  (OID 1.3.101.112 = id-EdDSA Ed25519)
    //   03 21 00  (BIT STRING, 33 bytes, 0 unused bits)
    //   <32 byte key>
    const DER_PREFIX_ED25519 = Buffer.from("302a300506032b6570032100", "hex");
    let keyBuffer;
    if (pubKeyDer.length === 32) {
        keyBuffer = Buffer.concat([DER_PREFIX_ED25519, pubKeyDer]);
    }
    else if (pubKeyDer.length === 44) {
        // Already has DER prefix (44 = 12 prefix + 32 key)
        keyBuffer = pubKeyDer;
    }
    else {
        // Unknown format — skip
        return false;
    }
    const verifier = (0, node_crypto_1.createVerify)("Ed25519");
    verifier.update(canonicalPayload, "utf8");
    return verifier.verify({ key: keyBuffer, format: "der", type: "spki" }, sig);
}
function verifySignatures(bundleDirPath) {
    const failures = [];
    const warnings = [];
    let signaturesChecked = 0;
    let signaturesValid = 0;
    let signaturesInvalid = 0;
    let unsignedLegacyDemoCount = 0;
    // Load public keys registry
    const pkPath = path.join(bundleDirPath, "public_keys.json");
    const pkJson = readJson(pkPath);
    const keysArray = Array.isArray((pkJson || {}).keys)
        ? pkJson.keys
        : [];
    const keyMap = new Map(); // public_key_id → base64 public key
    for (const k of keysArray) {
        if (typeof k.public_key_id === "string" && typeof k.public_key === "string") {
            keyMap.set(k.public_key_id, k.public_key);
        }
    }
    // Load reveals — these are the records that may contain signatures
    const reveals = readJsonl(path.join(bundleDirPath, "reveals.jsonl"));
    // Load commitments for cross-reference
    const commitments = readJsonl(path.join(bundleDirPath, "commitments.jsonl"));
    const commitMap = new Map();
    for (const c of commitments) {
        if (typeof c.commitment_id === "string")
            commitMap.set(c.commitment_id, c);
    }
    for (const reveal of reveals) {
        const hasSignature = "ed25519_signature" in reveal ||
            "signature" in reveal ||
            "sig" in reveal;
        if (!hasSignature) {
            unsignedLegacyDemoCount++;
            continue;
        }
        signaturesChecked++;
        const sig = reveal.ed25519_signature ||
            reveal.signature ||
            reveal.sig;
        const pkId = reveal.public_key_id;
        if (!pkId) {
            signaturesInvalid++;
            failures.push({
                commitment_id: reveal.commitment_id,
                reason: "missing_public_key_id",
            });
            continue;
        }
        const pubKey = keyMap.get(pkId);
        if (!pubKey) {
            signaturesInvalid++;
            failures.push({
                commitment_id: reveal.commitment_id,
                reason: "unknown_public_key_id",
                public_key_id: pkId,
            });
            continue;
        }
        // Canonicalize the signed payload: decision_payload only
        const decisionPayload = reveal.decision_payload;
        if (!decisionPayload) {
            signaturesInvalid++;
            failures.push({
                commitment_id: reveal.commitment_id,
                reason: "missing_decision_payload",
            });
            continue;
        }
        const canonicalPayload = canonicalJson(decisionPayload);
        const computedPayloadHash = sha256Hex(canonicalPayload);
        // Check payload hash matches commitment's commit_payload_hash
        const commitment = commitMap.get(reveal.commitment_id);
        if (commitment) {
            const expectedHash = commitment.commit_payload_hash;
            if (expectedHash && expectedHash !== computedPayloadHash) {
                signaturesInvalid++;
                failures.push({
                    commitment_id: reveal.commitment_id,
                    reason: "canonicalization_drift",
                    expected_hash: expectedHash,
                    computed_hash: computedPayloadHash,
                });
                continue;
            }
        }
        // Verify Ed25519 signature
        try {
            const valid = verifyEd25519(pubKey, sig, canonicalPayload);
            if (valid) {
                signaturesValid++;
            }
            else {
                signaturesInvalid++;
                failures.push({
                    commitment_id: reveal.commitment_id,
                    reason: "signature_invalid",
                    public_key_id: pkId,
                });
            }
        }
        catch (err) {
            signaturesInvalid++;
            failures.push({
                commitment_id: reveal.commitment_id,
                reason: "signature_verification_error",
                error: String(err),
            });
        }
    }
    // Determine status
    let status;
    if (signaturesChecked === 0 && unsignedLegacyDemoCount > 0) {
        status = "WARN";
        warnings.push(`All ${unsignedLegacyDemoCount} records are legacy unsigned demo records. ` +
            "Independent authorship verification is NOT possible for this bundle.");
    }
    else if (signaturesChecked === 0) {
        status = "NOT_APPLICABLE";
        warnings.push("No signature fields found in any bundle record.");
    }
    else if (signaturesInvalid > 0) {
        status = "FAIL";
    }
    else {
        status = "PASS";
    }
    return {
        schema_version: "agent_arena.signature_second_verifier.v1",
        generated_at: nowISO(),
        bundle_dir: bundleDirPath,
        status,
        signatures_checked: signaturesChecked,
        signatures_valid: signaturesValid,
        signatures_invalid: signaturesInvalid,
        unsigned_legacy_demo_count: unsignedLegacyDemoCount,
        public_keys_checked: keyMap.size,
        canonicalization_method: "canonical_json_sorted_keys_decision_payload_only",
        failures,
        warnings,
        limitations: [
            "Demo bundle contains legacy unsigned records; independent authorship verification is not possible.",
            "Signature scheme assumed: Ed25519 with canonical JSON of decision_payload.",
            "Public keys are operator-provided; no independent key distribution.",
            "WARN status on unsigned records is not equivalent to PASS.",
            "A future signed bundle would enable full independent authorship verification.",
        ],
    };
}
// CLI entry point
if (require.main === module) {
    const bundleDir = process.argv[2];
    if (!bundleDir) {
        process.stderr.write("Usage: node dist/second_signature_verifier.js <bundle-dir>\n");
        process.exit(2);
    }
    const result = verifySignatures(path.resolve(bundleDir));
    process.stdout.write(JSON.stringify(result, null, 2) + "\n");
    process.exit(result.status === "PASS" || result.status === "WARN" ? 0 : 1);
}
