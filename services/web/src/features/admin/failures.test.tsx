import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../../App";
import { ApiError, type FailureDetails } from "../../api";
import { failure, fakeApi, fakeSession } from "../../testing/fakes";

const CLAIM = "7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f";
afterEach(() => vi.useRealTimers());

function open(path: string, api = fakeApi()) {
  window.history.replaceState(null, "", path);
  render(<App session={fakeSession("admin@example.com", "admin")} api={api} />);
  return api;
}
const button = (name: string) => screen.findByRole("button", { name });

test("the list opens with open events and shows what is needed to choose one", async () => {
  const api = open("/admin/failures");
  const rows = within(await screen.findByRole("table", { name: "Failed events" })).getAllByRole(
    "row",
  );
  expect(api.listFailures).toHaveBeenCalledExactlyOnceWith({ state: "OPEN" });
  expect(rows[1]?.textContent).toMatch(
    /^claim.submitted.v1Claim claim-1adjudicatorPermanentError4Dec 22, 2026.*Open$/,
  );
  const link = screen.getByRole("link", { name: "claim.submitted.v1" });
  expect(link.getAttribute("href")).toBe("/admin/failures/failure-1");
});

test("filters by service, state and claim", async () => {
  const api = open("/admin/failures");
  await userEvent.selectOptions(await screen.findByLabelText("Service"), "data-uploader");
  await userEvent.selectOptions(screen.getByLabelText("Show"), "");
  await userEvent.type(screen.getByLabelText("Claim number"), "7b1c");
  await userEvent.click(await button("Find"));
  expect(await screen.findByText(/Copy the whole claim number/)).toBeDefined();
  expect(api.listFailures).toHaveBeenLastCalledWith({ service: "data-uploader" });
  await userEvent.clear(screen.getByLabelText("Claim number"));
  await userEvent.type(screen.getByLabelText("Claim number"), ` ${CLAIM} `);
  api.listFailures.mockResolvedValueOnce({ items: [], next_cursor: null });
  await userEvent.click(await button("Find"));
  expect(api.listFailures).toHaveBeenLastCalledWith({ service: "data-uploader", claim_id: CLAIM });
  expect(await screen.findByText("No failed events here.")).toBeDefined();
});

test("one event: error as text, link to the claim, history", async () => {
  const api = fakeApi();
  const at = "2026-12-22T11:00:00Z";
  const more: FailureDetails["history"] = [
    { event: "DISCARDED", at, by: "admin@example.com", note: "Test data", error_type: null },
  ];
  api.getFailure.mockResolvedValueOnce(
    failure({ state: "DISCARDED", history: [...failure().history, ...more] }),
  );
  open("/admin/failures/failure-1", api);
  expect(await screen.findByText("unknown <b>claim</b> type")).toBeDefined();
  expect(screen.getByRole("link", { name: "claim-1" }).getAttribute("href")).toBe(
    "/reviews/claim-1",
  );
  const history = within(screen.getByRole("list", { name: "History" })).getAllByRole("listitem");
  for (const text of ["Discarded by the service", "by admin@example.com", "Test data"]) {
    expect(history[1]?.textContent).toContain(text);
  }
  expect(screen.queryByRole("button", { name: "Replay" })).toBeNull(); // nothing left to do
});

test("a replay needs a note, then the page follows it to the end", async () => {
  const api = open("/admin/failures/failure-1");
  await userEvent.click(await button("Replay"));
  expect(screen.getByText(/Say why/).id).toBe("note-error");
  expect(document.activeElement).toBe(screen.getByLabelText("Note"));
  expect(api.requestFailureAction).not.toHaveBeenCalled();

  await userEvent.type(screen.getByLabelText("Note"), "Fixed");
  vi.useFakeTimers();
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Replay" }));
  });
  expect(api.requestFailureAction).toHaveBeenCalledWith("failure-1", "REPLAY", "Fixed");
  const status = () => document.querySelector(".announcement")?.textContent;
  expect(status()).toBe("Replay requested");
  expect(screen.queryByRole("button", { name: "Replay" })).toBeNull();

  api.getFailure.mockResolvedValue(failure({ state: "SOLVED" }));
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(status()).toBe("Solved");
  const asked = api.getFailure.mock.calls.length;
  await act(() => vi.advanceTimersByTimeAsync(10000));
  expect(api.getFailure.mock.calls.length).toBe(asked); // done: no more questions
});

test("a replay that fails for good is open again, with the new error", async () => {
  vi.useFakeTimers();
  const api = fakeApi();
  api.getFailure
    .mockResolvedValueOnce(failure({ state: "REPLAYED" }))
    .mockResolvedValue(failure({ error_type: "NewError" }));
  open("/admin/failures/failure-1", api);
  await act(() => vi.advanceTimersByTimeAsync(0)); // the first answer starts the waiting
  await act(() => vi.advanceTimersByTimeAsync(2100));
  expect(screen.getByText("NewError")).toBeDefined();
  expect(screen.getByRole("button", { name: "Replay" })).toBeDefined();
});

test("discarding asks first", async () => {
  const api = open("/admin/failures/failure-1");
  await userEvent.type(await screen.findByLabelText("Note"), "Test data");
  await userEvent.click(await button("Discard"));
  expect(screen.getByText(/never tried again/)).toBeDefined();
  expect(api.requestFailureAction).not.toHaveBeenCalled();
  await userEvent.click(await button("Yes, discard it"));
  expect(api.requestFailureAction).toHaveBeenCalledWith("failure-1", "DISCARD", "Test data");
});

test("if another admin was faster, the page shows how things stand", async () => {
  const api = open("/admin/failures/failure-1");
  await userEvent.type(await screen.findByLabelText("Note"), "Fixed");
  api.requestFailureAction.mockRejectedValueOnce(new ApiError(409, "NOT_OPEN"));
  api.getFailure.mockResolvedValueOnce(failure({ state: "SOLVED" }));
  await userEvent.click(await button("Replay"));
  expect(await screen.findByText("Solved")).toBeDefined();
});
