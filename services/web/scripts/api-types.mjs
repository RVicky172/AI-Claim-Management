// Writes src/api-types.ts from the contract: npm run api-types
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

const contract = "../../shared/contracts/openapi/claims-api.v1.yaml";
const target = "src/api-types.ts";
// Not an installed library: it does not accept our TypeScript version.
execFileSync("npx", ["-y", "openapi-typescript@7.13.0", contract, "-o", target], {
  stdio: "inherit",
  shell: process.platform === "win32",
});
const text = readFileSync(contract, "utf8").replaceAll("\r\n", "\n");
const fingerprint = createHash("sha256").update(text).digest("hex");
const head = `// Made from claims-api.v1.yaml by "npm run api-types". Do not edit.\n// Contract: ${fingerprint}\n`;
writeFileSync(target, head + readFileSync(target, "utf8"));
