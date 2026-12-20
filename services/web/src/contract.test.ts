/** Things that must fit together: the API contract, the container settings and the code. */
import { expect, test } from "vitest";
import contract from "../../../shared/contracts/openapi/claims-api.v1.yaml?raw";
import nginx from "../nginx.conf.template?raw";
import types from "./api-types.ts?raw";

const SETTINGS = [
  "API_URL",
  "FIREBASE_API_KEY",
  "FIREBASE_EMULATOR_URL",
  "FIREBASE_PROJECT_ID",
  "STORAGE_URL",
];

test("the types belong to the current contract; if not, run: npm run api-types", async () => {
  const bytes = new TextEncoder().encode(contract.replaceAll("\r\n", "\n"));
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  expect(types).toContain(Array.from(hash, (byte) => byte.toString(16).padStart(2, "0")).join(""));
});

test("the image takes its settings when it starts", () => {
  const used = new Set([...nginx.matchAll(/\$\{(\w+)\}/g)].map(([, name]) => name));
  expect([...used].sort()).toEqual(SETTINGS);
});

test("the browser may load code from here only and talk to known addresses only", () => {
  const policy = /Content-Security-Policy "([^"]+)" always/.exec(nginx)?.[1]?.split("; ");
  expect(policy).toContain("default-src 'none'");
  expect(policy).toContain("script-src 'self'");
  expect(policy?.find((rule) => rule.startsWith("connect-src"))?.split(" ")).toEqual([
    "connect-src",
    "'self'",
    // biome-ignore-start lint/suspicious/noTemplateCurlyInString: nginx fills these in
    "${API_URL}",
    "${STORAGE_URL}",
    "https://identitytoolkit.googleapis.com",
    "https://securetoken.googleapis.com",
    "${FIREBASE_EMULATOR_URL}",
    // biome-ignore-end lint/suspicious/noTemplateCurlyInString: nginx fills these in
  ]);
  expect(nginx.match(/^ {4}add_header/gm)).toHaveLength(3);
  expect(nginx).not.toMatch(/^ {8}add_header/m); // one in a location would drop all three
});
