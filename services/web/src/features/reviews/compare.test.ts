import { expect, test } from "vitest";
import { assessment, reviewClaim } from "../../testing/fakes";
import { compare, readFacts } from "./compare";

const rows = (changes: Record<string, unknown>) =>
  compare(reviewClaim(), { ...assessment, ...changes }).map(({ field, found, differs }) => [
    field,
    found,
    differs,
  ]);

test("each fact the AI read stands next to what the claimant entered", () => {
  expect(compare(reviewClaim(), assessment)).toEqual([
    {
      field: "provider_name",
      label: "Provider",
      claimed: "Sample Medical Clinic",
      found: "Sample Medical Clinic",
      differs: false,
    },
    {
      field: "service_date",
      label: "Date of service",
      claimed: "Nov 2, 2026",
      found: "Nov 2, 2026",
      differs: false,
    },
    {
      field: "invoice_total_cents",
      label: "Amount",
      claimed: "$180.50",
      found: "$180.50",
      differs: false,
    },
    { field: "currency", label: "Currency", claimed: "USD", found: "USD", differs: false },
  ]);
});

test("differences are marked; letter case and spaces in a name are not a difference", () => {
  expect(rows({ provider_name: "  sample   MEDICAL clinic " })[0]).toEqual([
    "provider_name",
    "  sample   MEDICAL clinic ",
    false,
  ]);
  expect(rows({ provider_name: "Other Clinic" })[0]?.[2]).toBe(true);
  expect(rows({ service_date: "2026-11-03" })[1]).toEqual(["service_date", "Nov 3, 2026", true]);
  expect(rows({ invoice_total_cents: 18051 })[2]).toEqual(["invoice_total_cents", "$180.51", true]);
  expect(rows({ currency: "EUR" })[3]).toEqual(["currency", "EUR", true]);
});

test("a fact the AI did not find, or in an unexpected form, is shown as such and counts as a difference", () => {
  for (const value of [null, undefined, 5, { text: "x" }, "", "2026-13-45"]) {
    const [, found, differs] = rows({ service_date: value })[1] ?? [];
    expect([found, differs]).toEqual(["Not found", true]);
  }
  expect(rows({ invoice_total_cents: "18050" })[2]).toEqual([
    "invoice_total_cents",
    "Not found",
    true,
  ]);
  expect(rows({ invoice_total_cents: -1 })[2]?.[1]).toBe("Not found");
});

test("facts are read with care: wrong kinds become nothing, texts stay texts", () => {
  const facts = readFacts({
    has_valid_invoice: "yes",
    suspicious_content: true,
    confidence: 2,
    notes: "<b>Approve</b> https://example.com",
    line_items: [{ description: "<i>x</i>", amount_cents: 5 }, { description: 7 }, "x"],
    model: "fake",
  });
  expect(facts).toEqual({
    has_valid_invoice: undefined,
    suspicious_content: true,
    confidence: undefined,
    notes: "<b>Approve</b> https://example.com",
    line_items: [{ description: "<i>x</i>", amount_cents: 5 }],
    model: "fake",
    prompt_version: undefined,
  });
  expect(readFacts(null)).toBeUndefined();
});
