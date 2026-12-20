import { expect, test } from "vitest";
import { pdf } from "../../testing/fakes";
import { type ClaimDraft, checkClaim, EMPTY, toCents, toRequest } from "./check-claim";

const now = new Date(2026, 11, 20, 23, 30);
const good: ClaimDraft = {
  claim_type: "MEDICAL",
  provider_name: " Sample Medical Clinic ",
  service_date: "2026-12-20",
  amount: "180.15",
  description: "",
  files: [pdf()],
};
const MIB = 1024 * 1024;
const big = (size: number, name = "a.pdf", type = "application/pdf") =>
  Object.defineProperty(new File([], name, { type }), "size", { value: size });

test.each([
  ["180", 18000],
  ["180.5", 18050],
  ["180.15", 18015],
  ["$1,250.50", 125050],
  ["0.01", 1],
  ["180.155", undefined],
  ["1,25", undefined],
  ["-5", undefined],
  ["", undefined],
])("%s dollars", (text, cents) => expect(toCents(text)).toBe(cents));

test("a good claim has no errors and becomes a request", () => {
  expect(checkClaim(good, now)).toEqual({});
  expect(toRequest(good)).toMatchObject({
    provider_name: "Sample Medical Clinic",
    amount_cents: 18015,
    documents: [{ filename: "invoice.pdf", content_type: "application/pdf", size_bytes: 3 }],
  });
});

test("an empty form names every required field", () => {
  expect(Object.keys(checkClaim(EMPTY, now))).toEqual(
    Object.keys(EMPTY).filter((name) => name !== "description"),
  );
});

test.each<[string, Partial<ClaimDraft>, string | undefined]>([
  ["one character", { provider_name: " a " }, "provider_name"],
  ["121 characters", { provider_name: "a".repeat(121) }, "provider_name"],
  ["tomorrow", { service_date: "2026-12-21" }, "service_date"],
  ["nothing", { amount: "0" }, "amount"],
  ["100,000", { amount: "100,000" }, undefined],
  ["too much", { amount: "100,000.01" }, "amount"],
  ["501 characters", { description: "a".repeat(501) }, "description"],
  ["4 files", { files: [pdf(), pdf(), pdf(), pdf()] }, "files"],
  ["an empty file", { files: [big(0)] }, "files"],
  ["exactly 5 MiB twice", { files: [big(5 * MIB), big(5 * MIB)] }, undefined],
  ["over 5 MiB", { files: [big(5 * MIB + 1)] }, "files"],
  ["over 10 MiB", { files: [big(5 * MIB), big(5 * MIB), big(1)] }, "files"],
  ["another type", { files: [big(9, "a.txt", "text/plain")] }, "files"],
  ["a type known by name only", { files: [big(9, "a.JPG", "")] }, undefined],
])("%s", (_, change, field) => {
  expect(Object.keys(checkClaim({ ...good, ...change }, now))).toEqual(field ? [field] : []);
});
