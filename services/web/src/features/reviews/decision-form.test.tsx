import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "../../App";
import { ApiError } from "../../api";
import { fakeApi, fakeSession, reviewClaim } from "../../testing/fakes";

function open(api: ReturnType<typeof fakeApi>) {
  window.history.replaceState(null, "", "/reviews/claim-1");
  render(<App session={fakeSession("staff@example.com", "adjudicator")} api={api} />);
}
const form = async () => screen.findByRole("form", { name: "Your decision" });
const type = async (label: string, text: string) => {
  const box = screen.getByLabelText(label);
  await userEvent.clear(box);
  if (text) await userEvent.type(box, text);
};
const save = () => userEvent.click(screen.getByRole("button", { name: "Save decision" }));

test("the form is there only when the API says this person may decide", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(reviewClaim({ may_decide: false }));
  open(api);
  await screen.findByRole("heading", { name: "Review claim" });
  await screen.findByText("Sample Medical Clinic", { selector: "dd" });
  expect(screen.queryByRole("form", { name: "Your decision" })).toBeNull();
});

test("an approval with a corrected AI value is sent as the API expects, then the review shows", async () => {
  const api = fakeApi();
  open(api);
  await form();
  await userEvent.click(screen.getByRole("radio", { name: "Approve" }));
  await type("Approved amount in US dollars", "150");
  await type("Note", "Called the clinic.");
  await userEvent.click(screen.getByRole("radio", { name: "Partly correct" }));
  await userEvent.click(screen.getByRole("button", { name: "Add a correction" }));
  await userEvent.selectOptions(screen.getByLabelText("Field 1"), "invoice_total_cents");
  await type("Right value 1", "150.00");
  await type("Comment on the AI (optional)", "Read the wrong line.");
  await save();
  expect(api.decideClaim).toHaveBeenCalledWith("claim-1", {
    outcome: "APPROVED",
    approved_amount_cents: 15000,
    note: "Called the clinic.",
    ai_feedback: {
      verdict: "PARTLY_CORRECT",
      corrections: [{ field: "invoice_total_cents", correct_value: 15000 }],
      comment: "Read the wrong line.",
    },
  });
  expect(screen.queryByRole("form", { name: "Your decision" })).toBeNull();
});

test("a rejection of a claim without an AI result asks for no verdict", async () => {
  const api = fakeApi();
  api.getReviewClaim.mockResolvedValueOnce(reviewClaim({ assessment: null }));
  open(api);
  await form();
  expect(screen.queryByRole("radio", { name: "Correct" })).toBeNull();
  await userEvent.click(screen.getByRole("radio", { name: "Reject" }));
  expect(screen.queryByLabelText("Approved amount in US dollars")).toBeNull();
  await type("Note", "No invoice at all.");
  await save();
  expect(api.decideClaim).toHaveBeenCalledWith("claim-1", {
    outcome: "REJECTED",
    note: "No invoice at all.",
  });
});

test("mistakes are shown at their field before anything is sent, and the focus goes to the first", async () => {
  const api = fakeApi();
  open(api);
  await form();
  await save();
  expect(api.decideClaim).not.toHaveBeenCalled();
  expect(screen.getByRole("radio", { name: "Approve" }).getAttribute("aria-invalid")).toBe("true");
  expect(document.activeElement).toBe(screen.getByRole("radio", { name: "Approve" }));
  for (const text of [
    "Choose approve or reject",
    "Write 3 to 500 characters",
    "Say whether the AI was right",
  ]) {
    expect(screen.getByText(text)).toBeDefined();
  }
});

test("a refusal by the API is shown at the field it names", async () => {
  const api = fakeApi();
  api.decideClaim.mockRejectedValueOnce(
    new ApiError(422, "VALIDATION_FAILED", [
      {
        field: "approved_amount_cents",
        message: "Give an amount from 1 cent up to the claimed amount",
      },
    ]),
  );
  open(api);
  await form();
  await userEvent.click(screen.getByRole("radio", { name: "Approve" }));
  await type("Approved amount in US dollars", "100");
  await type("Note", "Checked.");
  await userEvent.click(screen.getByRole("radio", { name: "Correct" }));
  await save();
  const amount = screen.getByLabelText("Approved amount in US dollars");
  expect(amount.getAttribute("aria-invalid")).toBe("true");
  expect(screen.getByText("Give an amount from 1 cent up to the claimed amount")).toBeDefined();
});

test("if someone else was faster, the page says so and shows their review", async () => {
  const api = fakeApi();
  api.decideClaim.mockRejectedValueOnce(new ApiError(409, "ALREADY_REVIEWED"));
  api.getReviewClaim
    .mockResolvedValueOnce(reviewClaim())
    .mockResolvedValueOnce(reviewClaim({ may_decide: false }));
  open(api);
  await form();
  await userEvent.click(screen.getByRole("radio", { name: "Reject" }));
  await type("Note", "Not covered.");
  await userEvent.click(screen.getByRole("radio", { name: "Correct" }));
  await save();
  expect(await screen.findByText("Someone else has just reviewed this claim.")).toBeDefined();
  expect(api.getReviewClaim).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole("form", { name: "Your decision" })).toBeNull();
});

test("the controls come in reading order, so the keyboard follows the form", async () => {
  const api = fakeApi();
  open(api);
  const decision = await form();
  await userEvent.click(within(decision).getByRole("radio", { name: "Approve" }));
  await userEvent.click(within(decision).getByRole("radio", { name: "Incorrect" }));
  await userEvent.click(within(decision).getByRole("button", { name: "Add a correction" }));
  const names = [...decision.querySelectorAll("input, select, textarea, button")].map(
    (control) =>
      control.getAttribute("aria-label") ??
      (control as HTMLInputElement).labels?.[0]?.textContent ??
      control.textContent,
  );
  expect(names).toEqual([
    "Approve",
    "Reject",
    "Approved amount in US dollars",
    "Note",
    "Correct",
    "Partly correct",
    "Incorrect",
    "Field 1",
    "Right value 1",
    "Remove correction 1",
    "Add a correction",
    "Comment on the AI (optional)",
    "Save decision",
  ]);
});
