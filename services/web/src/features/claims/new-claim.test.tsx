import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../../App";
import { ApiError } from "../../api";
import { claim, fakeApi, fakeSession, pdf, upload } from "../../testing/fakes";

const field = (label: RegExp) => screen.getByLabelText<HTMLInputElement>(label);
const click = (name: string) => userEvent.click(screen.getByRole("button", { name }));

/** The filled-in form, with two files. */
async function fillIn(api = fakeApi()) {
  window.history.replaceState(null, "", "/claims/new");
  render(<App session={fakeSession("sample-user-001@example.com")} api={api} />);
  await screen.findByLabelText(/^Type/); // the form waits for the role
  const type = (label: RegExp, value: string) =>
    fireEvent.change(field(label), { target: { value } });
  type(/^Type/, "MEDICAL");
  type(/^Provider/, "Sample Medical Clinic");
  type(/^Date of service/, "2026-11-02");
  type(/^Amount/, "180.50");
  await userEvent.upload(field(/^Documents/), [pdf("invoice.pdf"), pdf("receipt.pdf")]);
  return api;
}
const twoFiles = {
  claim: claim({
    status: "DRAFT",
    documents: ["invoice.pdf", "receipt.pdf"].map((filename, i) => ({
      document_id: `doc-${i + 1}`,
      filename,
      content_type: "application/pdf",
      size_bytes: 3,
    })),
  }),
  uploads: [upload("doc-1"), upload("doc-2")],
};

test("mistakes are shown at their fields and nothing is sent", async () => {
  const api = await fillIn();
  fireEvent.change(field(/^Amount/), { target: { value: "free" } });
  await click("Continue");
  const amount = field(/^Amount/);
  expect(document.activeElement).toBe(amount);
  const message = document.getElementById(amount.getAttribute("aria-describedby") ?? "");
  expect(message?.textContent).toContain("Enter an amount");
  expect(api.createClaim).not.toHaveBeenCalled();
});

test("summary, back without losing anything, confirm, and the claim opens", async () => {
  const api = await fillIn();
  await click("Continue");
  for (const text of ["$180.50", "Nov 2, 2026", "Medical"])
    expect(screen.getByText(text)).toBeDefined();
  expect(screen.getByText(/nothing can be changed/)).toBeDefined();
  await click("Back");
  expect(field(/^Amount/).value).toBe("180.50");
  expect(screen.getByText("receipt.pdf")).toBeDefined();
  await click("Continue");
  expect(api.createClaim).not.toHaveBeenCalled();

  let arrived = () => {};
  api.sendFile.mockImplementationOnce((_, __, progress) => {
    progress(40);
    return new Promise((resolve) => {
      arrived = resolve;
    });
  });
  const submit = screen.getByRole("button", { name: "Submit claim" });
  fireEvent.click(submit);
  fireEvent.click(submit);
  const bar = await screen.findByRole("progressbar", { name: "Sending invoice.pdf" });
  expect(bar).toHaveProperty("value", 40);
  arrived();
  expect(await screen.findByRole("heading", { name: "Claim" })).toBeDefined();
  expect(window.location.pathname).toBe("/claims/claim-1");
  expect(api.createClaim).toHaveBeenCalledOnce();
});

test("trying again uses the same key and sends only the missing file", async () => {
  const api = await fillIn();
  api.createClaim.mockResolvedValueOnce(twoFiles);
  api.createClaim.mockResolvedValueOnce({ ...twoFiles, uploads: [upload("doc-2")] });
  api.sendFile.mockResolvedValueOnce().mockRejectedValueOnce(new ApiError(0, "NETWORK"));
  await click("Continue");
  await click("Submit claim");
  expect(screen.getByRole("alert").textContent).toContain("could not reach the server");
  await click("Try again");
  await waitFor(() => expect(api.submitClaim).toHaveBeenCalledOnce());
  const [first, second] = api.createClaim.mock.calls.map(([, key]) => key);
  expect(first).toBe(second);
  expect(api.sendFile.mock.calls.map(([, file]) => file.name)).toEqual([
    "invoice.pdf",
    "receipt.pdf",
    "receipt.pdf",
  ]);
});

test("a refused field goes back to the form", async () => {
  const api = await fillIn();
  const errors = [{ field: "amount_cents", message: "Too high." }];
  api.createClaim.mockRejectedValueOnce(new ApiError(422, "VALIDATION_FAILED", errors));
  await click("Continue");
  await click("Submit claim");
  expect(screen.getByText("Too high.").id).toBe("amount-error");
});

test("a refused document leads to a new claim with the same details", async () => {
  const api = await fillIn();
  const errors = [{ field: "documents.1", message: "Not a PDF." }];
  api.createClaim.mockResolvedValueOnce(twoFiles);
  api.submitClaim.mockRejectedValueOnce(new ApiError(422, "DOCUMENT_CONTENT_MISMATCH", errors));
  await click("Continue");
  await click("Submit claim");
  expect(screen.getByRole("alert").textContent).toContain("receipt.pdf");
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  await click("Start a new claim with these details");
  expect(field(/^Provider/).value).toBe("Sample Medical Clinic");
  expect(screen.queryByText("receipt.pdf")).toBeNull();
  await click("Continue");
  await click("Submit claim");
  const keys = api.createClaim.mock.calls.map(([, key]) => key);
  expect(new Set(keys).size).toBe(2);
});

test("leaving before submitting asks first", async () => {
  await fillIn();
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  const closing = () => {
    const event = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  };
  const home = screen.getByRole("link", { name: "Claims Reimbursement" });
  await userEvent.click(home);
  expect(window.location.pathname).toBe("/claims/new");
  expect(closing()).toBe(true);
  confirm.mockReturnValue(true);
  await userEvent.click(home);
  expect(await screen.findByRole("heading", { name: "My claims" })).toBeDefined();
  expect(closing()).toBe(false);
});
