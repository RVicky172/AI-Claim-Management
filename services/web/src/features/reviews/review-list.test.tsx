import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "../../App";
import { ApiError } from "../../api";
import { claim, fakeApi, fakeSession } from "../../testing/fakes";

const item = (changes: Parameters<typeof claim>[0] = {}, reviewed = false) => ({
  ...claim({ status: "NEEDS_REVIEW", submitted_at: "2026-11-03T10:00:00Z", ...changes }),
  reviewed,
});
function open(api: ReturnType<typeof fakeApi>) {
  window.history.replaceState(null, "", "/reviews");
  render(<App session={fakeSession("staff@example.com", "adjudicator")} api={api} />);
}

test("the list opens with the claims in review, oldest first as the API gives them", async () => {
  const api = fakeApi();
  api.listReviewClaims.mockResolvedValueOnce({
    items: [
      item(),
      item(
        { claim_id: "claim-2", provider_name: "Sample Dental Practice", claim_type: "DENTAL" },
        true,
      ),
    ],
    next_cursor: null,
  });
  open(api);
  expect(await screen.findByRole("heading", { name: "Review claims" })).toBeDefined();
  const rows = await screen.findAllByRole("listitem");
  expect(api.listReviewClaims).toHaveBeenCalledWith("NEEDS_REVIEW", undefined);
  for (const text of [
    "Sample Medical Clinic",
    "$180.50",
    "Medical",
    "Nov 2, 2026",
    "Submitted Nov 3, 2026",
    "In review",
  ]) {
    expect(rows[0]?.textContent).toContain(text);
  }
  expect(rows[0]?.textContent).not.toContain("Reviewed");
  expect(rows[1]?.textContent).toContain("Reviewed by a person");
  const link = screen.getByRole("link", { name: "Sample Medical Clinic" });
  expect(link.getAttribute("href")).toBe("/reviews/claim-1");
});

test("another status, or all, can be chosen", async () => {
  const api = fakeApi();
  open(api);
  await screen.findAllByRole("listitem");
  await userEvent.selectOptions(screen.getByLabelText("Show"), "APPROVED");
  await userEvent.selectOptions(screen.getByLabelText("Show"), "");
  expect(api.listReviewClaims.mock.calls).toEqual([
    ["NEEDS_REVIEW", undefined],
    ["APPROVED", undefined],
    [undefined, undefined],
  ]);
});

test("more claims load on request, and a failure can be tried again", async () => {
  const api = fakeApi();
  api.listReviewClaims
    .mockResolvedValueOnce({ items: [item()], next_cursor: "next" })
    .mockRejectedValueOnce(new ApiError(503, "DATABASE_UNAVAILABLE", [], "trace-9"))
    .mockResolvedValueOnce({ items: [item({ claim_id: "claim-2" })], next_cursor: null });
  open(api);
  await userEvent.click(await screen.findByRole("button", { name: "Show more" }));
  expect((await screen.findByRole("alert")).textContent).toContain("trace-9");
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findAllByRole("listitem")).toHaveLength(2);
  expect(api.listReviewClaims.mock.calls.slice(1)).toEqual([
    ["NEEDS_REVIEW", "next"],
    ["NEEDS_REVIEW", "next"],
  ]);
  expect(screen.queryByRole("button", { name: "Show more" })).toBeNull();
});

test("an empty list says so", async () => {
  const api = fakeApi();
  api.listReviewClaims.mockResolvedValueOnce({ items: [], next_cursor: null });
  open(api);
  expect(await screen.findByText("No claims here.")).toBeDefined();
});

test("a claimant who opens the address gets what the API says", async () => {
  const api = fakeApi();
  api.listReviewClaims.mockRejectedValueOnce(new ApiError(403, "FORBIDDEN"));
  window.history.replaceState(null, "", "/reviews");
  render(<App session={fakeSession("sample-user-001@example.com")} api={api} />);
  expect((await screen.findByRole("alert")).textContent).toBeTruthy();
  expect(screen.queryAllByRole("listitem")).toHaveLength(0);
});
