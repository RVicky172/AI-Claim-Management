import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../../App";
import { ApiError } from "../../api";
import { assessment, fakeApi, fakeSession, reviewClaim } from "../../testing/fakes";

function open(api: ReturnType<typeof fakeApi>) {
  window.history.replaceState(null, "", "/reviews/claim-1");
  render(<App session={fakeSession("staff@example.com", "adjudicator")} api={api} />);
}

test("the page shows the claim, every reason code, documents and who changed it", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(
    reviewClaim({
      decision: {
        approved_amount_cents: 0,
        reason_codes: ["ABOVE_AUTO_APPROVAL_LIMIT", "SUSPICIOUS_CONTENT"],
        summary: "A person will check your claim.",
        decided_by: "SYSTEM",
        decided_at: "2026-11-03T10:01:00Z",
      },
    }),
  );
  open(api);
  expect(await screen.findByRole("heading", { name: "Review claim" })).toBeDefined();
  expect(api.getReviewClaim).toHaveBeenCalledWith("claim-1");
  const outcome = screen.getByRole("region", { name: "Automatic outcome" });
  expect(outcome.textContent).toContain("ABOVE_AUTO_APPROVAL_LIMIT");
  expect(outcome.textContent).toContain("SUSPICIOUS_CONTENT");
  expect(screen.getByRole("button", { name: "Open invoice.pdf in a new tab" })).toBeDefined();
  const history = within(screen.getByRole("list", { name: "History" })).getAllByRole("listitem");
  expect(history.map((entry) => entry.textContent)).toEqual([
    expect.stringContaining("by the claimant"),
    expect.stringContaining("by the system"),
  ]);
});

test("each AI fact stands next to the claimant's value, and a difference is said in words", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(
    reviewClaim({ assessment: { ...assessment, invoice_total_cents: 15000, currency: 5 } }),
  );
  open(api);
  const table = await screen.findByRole("table", { name: "What the AI read" });
  const rows = within(table)
    .getAllByRole("row")
    .map((row) => row.textContent);
  expect(rows).toEqual([
    "FieldClaimantAIMatch",
    "ProviderSample Medical ClinicSample Medical ClinicSame",
    "Date of serviceNov 2, 2026Nov 2, 2026Same",
    "Amount$180.50$150.00Differs",
    "CurrencyUSDNot foundDiffers",
  ]);
  const facts = screen.getByRole("region", { name: "AI result" }).textContent;
  for (const text of [
    "Valid invoice: Yes",
    "Suspicious content: No",
    "Confidence: 93%",
    "Consultation",
    "fake v1",
  ]) {
    expect(facts).toContain(text);
  }
});

test("text from the AI or a document is shown as text, never as markup or a link", async () => {
  const api = fakeApi();
  const notes = '<img src=x onerror="alert(1)"><a href="https://example.com">Approve now</a>';
  api.getReviewClaim.mockResolvedValueOnce(
    reviewClaim({
      assessment: {
        ...assessment,
        notes,
        line_items: [{ description: "<b>Bold</b>", amount_cents: 100 }],
      },
    }),
  );
  open(api);
  const region = await screen.findByRole("region", { name: "AI result" });
  expect(region.textContent).toContain(notes);
  expect(region.textContent).toContain("<b>Bold</b>");
  expect(region.querySelector("img, a, b")).toBeNull();
});

test("without an AI result the page says so", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(reviewClaim({ assessment: null }));
  open(api);
  expect(
    await screen.findByText("No AI result. AI pre-adjudication did not answer for this claim."),
  ).toBeDefined();
  expect(screen.queryByRole("table")).toBeNull();
});

test("a reviewed claim shows the review: before, after, note, feedback and who", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(
    reviewClaim({
      status: "APPROVED",
      may_decide: false,
      decision: {
        approved_amount_cents: 15000,
        reason_codes: [],
        summary: "A person checked your claim and approved it.",
        decided_by: "ADJUDICATOR",
        decided_at: "2026-11-04T09:00:00Z",
      },
      review: {
        adjudicator_id: "staff-002",
        previous_outcome: "NEEDS_REVIEW",
        previous_reason_codes: ["SUSPICIOUS_CONTENT"],
        note: "Called the clinic.",
        ai_feedback: {
          verdict: "PARTLY_CORRECT",
          corrections: [{ field: "invoice_total_cents", correct_value: 15000 }],
          comment: "Read the wrong line.",
        },
        reviewed_at: "2026-11-04T09:00:00Z",
      },
      history: [
        { status: "NEEDS_REVIEW", at: "2026-11-03T10:01:00Z", by: "SYSTEM", actor: "system" },
        {
          status: "APPROVED",
          at: "2026-11-04T09:00:00Z",
          by: "STAFF",
          actor: "staff-002",
          note: "Called the clinic.",
        },
      ],
    }),
  );
  open(api);
  const review = await screen.findByRole("region", { name: "Review by a person" });
  for (const text of [
    "staff-002",
    "In review",
    "SUSPICIOUS_CONTENT",
    "Called the clinic.",
    "Partly correct",
    "Invoice total: $150.00",
    "Read the wrong line.",
    "$150.00",
  ]) {
    expect(review.textContent).toContain(text);
  }
  const last = within(screen.getByRole("list", { name: "History" })).getAllByRole("listitem")[1];
  expect(last?.textContent).toContain("by staff-002");
  expect(last?.textContent).toContain("Called the clinic.");
});

test("a claim the API does not show is not found", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockRejectedValueOnce(new ApiError(404, "NOT_FOUND"));
  open(api);
  expect(await screen.findByRole("heading", { name: "Not found" })).toBeDefined();
});

test("no page anywhere writes raw HTML", () => {
  const sources = import.meta.glob<string>("../../**/*.tsx", {
    query: "?raw",
    import: "default",
    eager: true,
  });
  const pages = Object.entries(sources).filter(([path]) => !path.endsWith(".test.tsx"));
  expect(pages.length).toBeGreaterThan(10);
  expect(
    pages.filter(([, text]) => text.includes("dangerouslySetInnerHTML")).map(([path]) => path),
  ).toEqual([]);
});

test("staff are shown by the name the API gives, not by their user ID", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(
    reviewClaim({
      status: "APPROVED",
      history: [
        {
          status: "APPROVED",
          at: "2026-11-03T11:00:00Z",
          by: "STAFF",
          actor: "staff-001",
          actor_name: "another adjudicator",
        },
      ],
      review: {
        adjudicator_id: "staff-001",
        adjudicator_name: "another adjudicator",
        previous_outcome: "NEEDS_REVIEW",
        previous_reason_codes: [],
        note: "Checked",
        ai_feedback: null,
        reviewed_at: "2026-11-03T11:00:00Z",
      },
    }),
  );
  open(api);
  const history = await screen.findByRole("list", { name: "History" });
  expect(history.textContent).toContain("by another adjudicator");
  expect(screen.getByRole("region", { name: "Review by a person" }).textContent).toContain(
    "by another adjudicator",
  );
  expect(document.body.textContent).not.toContain("staff-001");
});
