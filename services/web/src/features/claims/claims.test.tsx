import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../../App";
import { ApiError } from "../../api";
import type { Role } from "../../session";
import { claim, fakeApi, fakeSession, pdf, upload } from "../../testing/fakes";

const draft = claim({ status: "DRAFT", history: [] });
function open(path: string, api: ReturnType<typeof fakeApi>, role: Role = "claimant") {
  window.history.replaceState(null, "", path);
  render(<App session={fakeSession("sample-user-001@example.com", role)} api={api} />);
}
const click = async (name: string) => userEvent.click(await screen.findByRole("button", { name }));

test("the list shows each claim and loads more on request", async () => {
  const api = fakeApi();
  api.listClaims
    .mockResolvedValueOnce({ items: [claim()], next_cursor: "next" })
    .mockRejectedValueOnce(new ApiError(503, "DATABASE_UNAVAILABLE", [], "trace-7"))
    .mockResolvedValueOnce({
      items: [claim({ claim_id: "claim-2", provider_name: "Sample Dental Practice" })],
      next_cursor: null,
    });
  open("/", api);
  const item = await screen.findByRole("listitem");
  for (const text of ["Sample Medical Clinic", "$180.50", "Medical", "Nov 2, 2026", "Submitted"]) {
    expect(item.textContent).toContain(text);
  }
  await click("Show more");
  expect(screen.getByRole("alert").textContent).toContain("trace-7");
  await click("Try again");
  expect(await screen.findAllByRole("listitem")).toHaveLength(2);
  expect(api.listClaims.mock.calls).toEqual([[undefined], ["next"], ["next"]]);
  expect(screen.queryByRole("button", { name: "Show more" })).toBeNull();
});

test("the list shows each outcome by its name", async () => {
  const api = fakeApi();
  const statuses = ["APPROVED", "REJECTED", "NEEDS_REVIEW"] as const;
  api.listClaims.mockResolvedValue({
    items: statuses.map((status) => claim({ claim_id: status, status })),
    next_cursor: null,
  });
  open("/", api);
  const items = await screen.findAllByRole("listitem");
  expect(items.map((item) => item.querySelector(".status")?.textContent)).toEqual([
    "Approved",
    "Rejected",
    "In review",
  ]);
});

test("without claims it invites to create one", async () => {
  const api = fakeApi();
  api.listClaims.mockResolvedValue({ items: [], next_cursor: null });
  open("/", api);
  expect(await screen.findByText(/Create your first one/)).toBeDefined();
});

test.each(["adjudicator", "admin"] as const)(
  "an %s cannot create or finish a claim",
  async (role) => {
    const api = fakeApi();
    api.listClaims.mockResolvedValue({ items: [], next_cursor: null });
    open("/", api, role);
    expect(await screen.findByText(/Only claimants can create them/)).toBeDefined();
    expect(screen.queryByRole("link", { name: "New claim" })).toBeNull();
    cleanup();
    open("/claims/new", api, role);
    expect(await screen.findByText(/Only claimants can create claims/)).toBeDefined();
    expect(screen.queryByLabelText(/^Amount/)).toBeNull();
    cleanup();
    api.getClaim.mockResolvedValue(draft);
    open("/claims/claim-1", api, role);
    expect(await screen.findByText("Sample Medical Clinic")).toBeDefined();
    await screen.findByRole("link", { name: "Review claims" });
    expect(screen.queryByRole("button", { name: "Submit claim" })).toBeNull();
  },
);

test("a claimant is offered a new claim", async () => {
  open("/", fakeApi());
  expect(await screen.findByRole("link", { name: "New claim" })).toBeDefined();
});

test("a document opens in a new tab with a link fetched at the click", async () => {
  const api = fakeApi();
  const tab = { opener: window, location: { href: "" }, close: vi.fn() };
  vi.spyOn(window, "open").mockReturnValue(tab as unknown as Window);
  open("/claims/claim-1", api);
  const button = await screen.findByRole("button", { name: "Open invoice.pdf in a new tab" });
  expect(api.documentUrl).not.toHaveBeenCalled();
  await userEvent.click(button);
  expect(tab).toMatchObject({
    opener: null,
    location: { href: "https://storage.example.com/signed" },
  });

  api.documentUrl.mockRejectedValueOnce(new ApiError(503, "STORAGE_UNAVAILABLE"));
  await userEvent.click(button);
  expect(tab.close).toHaveBeenCalledOnce();
  expect(screen.getByRole("alert").textContent).toContain("not available");
});

test("an unknown claim is not found", async () => {
  const api = fakeApi();
  api.getClaim.mockRejectedValue(new ApiError(404, "NOT_FOUND"));
  open("/claims/claim-9", api);
  expect(await screen.findByRole("heading", { name: "Not found" })).toBeDefined();
});

test("a draft is finished with the same file only", async () => {
  const api = fakeApi();
  api.getClaim.mockResolvedValue(draft);
  open("/claims/claim-1", api);
  const input = await screen.findByLabelText(/Choose invoice.pdf again/);
  const submit = screen.getByRole<HTMLButtonElement>("button", { name: "Submit claim" });
  for (const other of [pdf("other.pdf"), pdf("invoice.pdf", 4)]) {
    await userEvent.upload(input, other);
    expect(screen.getByText(/This is another file/)).toBeDefined();
    expect(submit.disabled).toBe(true);
  }
  const file = pdf();
  await userEvent.upload(input, file);
  const errors = [{ field: "documents.0", message: "Not a PDF." }];
  api.submitClaim.mockRejectedValueOnce(new ApiError(422, "DOCUMENT_CONTENT_MISMATCH", errors));
  await userEvent.click(submit);
  expect(screen.getByRole("link", { name: "Start a new claim" })).toBeDefined();
  expect(screen.getByText(/Wrong: invoice.pdf/)).toBeDefined();
  await click("Submit claim");
  await waitFor(() => expect(screen.queryByText("Finish this claim")).toBeNull());
  expect(api.sendFile).toHaveBeenCalledWith(upload(), file, expect.any(Function));
  expect(api.submitClaim).toHaveBeenCalledWith("claim-1");
});
