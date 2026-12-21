import { expect, test } from "vitest";
import { reviewClaim } from "../../testing/fakes";
import { type DecisionDraft, emptyDraft, toDecision } from "./check-decision";

const draft = (changes: Partial<DecisionDraft> = {}): DecisionDraft => ({
  ...emptyDraft,
  outcome: "APPROVED",
  amount: "180.50",
  note: "Invoice checked.",
  verdict: "CORRECT",
  ...changes,
});
const claim = reviewClaim(); // claimed $180.50, with an AI result
const fields = (changes: Partial<DecisionDraft>, of = claim) =>
  toDecision(of, draft(changes)).problems.map((p) => p.field);

test("a complete approval becomes the request body", () => {
  expect(toDecision(claim, draft())).toEqual({
    problems: [],
    decision: {
      outcome: "APPROVED",
      approved_amount_cents: 18050,
      note: "Invoice checked.",
      ai_feedback: { verdict: "CORRECT", corrections: [] },
    },
  });
});

test("a rejection without an AI result has no amount and no feedback", () => {
  const without = reviewClaim({ assessment: null });
  expect(toDecision(without, draft({ outcome: "REJECTED", amount: "5", verdict: "" }))).toEqual({
    problems: [],
    decision: { outcome: "REJECTED", note: "Invoice checked." },
  });
  expect(fields({ verdict: "CORRECT", outcome: "REJECTED" }, without)).toEqual(["ai_feedback"]);
});

test("the amount: from one cent up to the claimed amount, in dollars and cents", () => {
  expect(fields({ amount: "0.01" })).toEqual([]);
  expect(fields({ amount: "180.50" })).toEqual([]);
  for (const amount of ["0", "0.00", "180.51", "", "abc", "1.234", "-1", "1e2"]) {
    expect(fields({ amount })).toEqual(["approved_amount_cents"]);
  }
});

test("the note: 3 to 500 characters, spaces at the ends not counted", () => {
  expect(fields({ note: "abc" })).toEqual([]);
  expect(fields({ note: "x".repeat(500) })).toEqual([]);
  for (const note of ["ab", "  ab  ", "x".repeat(501)]) expect(fields({ note })).toEqual(["note"]);
});

test("an outcome and, with an AI result, a verdict must be chosen", () => {
  expect(fields({ outcome: "" })).toEqual(["outcome"]);
  expect(fields({ verdict: "" })).toEqual(["ai_feedback"]);
});

test("corrections: none for correct, 1 or more otherwise, each field once, each value of its kind", () => {
  const fix = (field: string, value: string) => ({ field, value });
  expect(fields({ corrections: [fix("currency", "USD")] })).toEqual(["ai_feedback.corrections"]);
  expect(fields({ verdict: "INCORRECT" })).toEqual(["ai_feedback.corrections"]);
  expect(
    fields({ verdict: "INCORRECT", corrections: [fix("currency", "USD"), fix("currency", "EUR")] }),
  ).toEqual(["ai_feedback.corrections.1.field"]);
  const bad: [string, string][] = [
    ["provider_name", "a"],
    ["provider_name", "x".repeat(121)],
    ["service_date", "2026-13-01"],
    ["invoice_total_cents", "1.234"],
    ["currency", "usd"],
    ["has_valid_invoice", "maybe"],
    ["", "x"],
  ];
  for (const [field, value] of bad) {
    expect(fields({ verdict: "PARTLY_CORRECT", corrections: [fix(field, value)] })).toEqual([
      field ? "ai_feedback.corrections.0.correct_value" : "ai_feedback.corrections.0.field",
    ]);
  }
});

test("corrected values are sent as their kind, and empty means 'none'", () => {
  const fix = (field: string, value: string) => ({ field, value });
  const result = toDecision(
    claim,
    draft({
      verdict: "INCORRECT",
      corrections: [
        fix("has_valid_invoice", "false"),
        fix("suspicious_content", "true"),
        fix("provider_name", "  Sample Dental Clinic "),
        fix("service_date", ""),
        fix("invoice_total_cents", "1,250.00"),
        fix("currency", "EUR"),
      ],
      comment: "  Read the wrong page. ",
    }),
  );
  expect(result.problems).toEqual([]);
  expect(result.decision?.ai_feedback).toEqual({
    verdict: "INCORRECT",
    corrections: [
      { field: "has_valid_invoice", correct_value: false },
      { field: "suspicious_content", correct_value: true },
      { field: "provider_name", correct_value: "Sample Dental Clinic" },
      { field: "service_date", correct_value: null },
      { field: "invoice_total_cents", correct_value: 125000 },
      { field: "currency", correct_value: "EUR" },
    ],
    comment: "Read the wrong page.",
  });
});

test("the comment: at most 500 characters", () => {
  expect(fields({ comment: "x".repeat(500) })).toEqual([]);
  expect(fields({ comment: "x".repeat(501) })).toEqual(["ai_feedback.comment"]);
});
