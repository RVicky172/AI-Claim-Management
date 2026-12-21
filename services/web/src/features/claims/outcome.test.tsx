/** The claim page waits for the outcome by itself. Time is pretended: no test waits. */
import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { ApiError, type Claim } from "../../api";
import { claim, fakeApi, fakeSession } from "../../testing/fakes";

const decided = (
  status: Claim["status"],
  changes: Partial<NonNullable<Claim["decision"]>> = {},
): Claim => ({
  ...claim({ status }),
  decision: {
    approved_amount_cents: status === "APPROVED" ? 15000 : 0,
    reason_codes: [status === "APPROVED" ? "ALL_CHECKS_PASSED" : "DETAILS_MISMATCH"],
    summary: status === "APPROVED" ? "Your claim is approved." : "A person will check your claim.",
    decided_by: "SYSTEM",
    decided_at: "2026-11-03T10:05:00Z",
    ...changes,
  },
  // An answer with more than the contract allows must not reach the page either.
  ...({ assessment: { notes: "Words the AI wrote" } } as object),
});

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const announced = () => document.querySelector("[role=status].announcement")?.textContent;

function open(api: ReturnType<typeof fakeApi>) {
  window.history.replaceState(null, "", "/claims/claim-1");
  return render(<App session={fakeSession("sample-user-001@example.com")} api={api} />);
}

test("a submitted claim asks every 5 seconds and shows the outcome when it arrives", async () => {
  const api = fakeApi();
  api.getClaim
    .mockResolvedValueOnce(claim())
    .mockResolvedValueOnce(claim())
    .mockResolvedValueOnce(decided("APPROVED"));
  open(api);
  await pass(0);
  expect(api.getClaim).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole("heading", { name: "Outcome" })).toBeNull();
  expect(announced()).toBe("");
  await pass(4999);
  expect(api.getClaim).toHaveBeenCalledTimes(1);
  await pass(1);
  expect(api.getClaim).toHaveBeenCalledTimes(2);
  await pass(5000);
  expect(api.getClaim).toHaveBeenCalledTimes(3);

  const outcome = screen.getByRole("region", { name: "Outcome" });
  for (const text of ["Your claim is approved.", "Approved amount", "$150.00", "Nov 3, 2026"]) {
    expect(outcome.textContent).toContain(text);
  }
  expect(announced()).toBe("Your claim has an outcome: Approved");
  for (const hidden of ["ALL_CHECKS_PASSED", "SYSTEM", "Words the AI wrote"]) {
    expect(document.body.textContent).not.toContain(hidden);
  }

  await pass(60_000);
  expect(api.getClaim).toHaveBeenCalledTimes(3);
});

test("after 2 minutes, 24 requests, it stops and says it takes longer", async () => {
  const api = fakeApi();
  open(api);
  await pass(0);
  await pass(5000 * 23);
  expect(screen.queryByText(/takes longer than usual/)).toBeNull();
  await pass(5000);
  expect(api.getClaim).toHaveBeenCalledTimes(1 + 24);
  expect(screen.getByText("This takes longer than usual. Look again later.")).toBeDefined();
  await pass(60_000);
  expect(api.getClaim).toHaveBeenCalledTimes(1 + 24);
});

test("leaving the page stops the asking", async () => {
  const api = fakeApi();
  const page = open(api);
  await pass(0);
  await pass(5000);
  expect(api.getClaim).toHaveBeenCalledTimes(2);
  page.unmount();
  await pass(60_000);
  expect(api.getClaim).toHaveBeenCalledTimes(2);
});

test("a failed request is ignored and the next one tries again", async () => {
  const api = fakeApi();
  api.getClaim
    .mockResolvedValueOnce(claim())
    .mockRejectedValueOnce(new ApiError(503, "DATABASE_UNAVAILABLE"))
    .mockResolvedValueOnce(decided("REJECTED", { summary: "The service date is too old." }));
  open(api);
  await pass(0);
  await pass(5000);
  await pass(5000);
  expect(screen.queryByRole("alert")).toBeNull();
  const outcome = screen.getByRole("region", { name: "Outcome" });
  expect(outcome.textContent).toContain("The service date is too old.");
  expect(outcome.textContent).not.toContain("Approved amount");
  expect(announced()).toBe("Your claim has an outcome: Rejected");
});

test("a claim decided before shows its outcome at once and does not ask again", async () => {
  const api = fakeApi();
  api.getClaim.mockResolvedValue(decided("NEEDS_REVIEW", { reason_codes: [] }));
  open(api);
  await pass(0);
  const outcome = screen.getByRole("region", { name: "Outcome" });
  expect(outcome.textContent).toContain("A person will check your claim.");
  expect(screen.getAllByText("In review").length).toBeGreaterThan(0);
  expect(announced()).toBe("");
  await pass(60_000);
  expect(api.getClaim).toHaveBeenCalledTimes(1);
});

test("the history says who changed the claim in words, never which person", async () => {
  const api = fakeApi();
  api.getClaim.mockResolvedValueOnce(
    claim({
      status: "APPROVED",
      history: [
        { status: "SUBMITTED", at: "2026-11-03T10:00:00Z", by: "CLAIMANT" },
        { status: "NEEDS_REVIEW", at: "2026-11-03T10:01:00Z", by: "SYSTEM" },
        { status: "APPROVED", at: "2026-11-04T09:00:00Z", by: "STAFF" },
      ],
    }),
  );
  open(api);
  await pass(0);
  const steps = screen.getAllByRole("listitem").filter((item) => item.closest(".history"));
  expect(steps.map((step) => step.textContent?.split(" by ")[1])).toEqual([
    "you",
    "the system",
    "staff",
  ]);
});
