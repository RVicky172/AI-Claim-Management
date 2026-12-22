import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../../App";
import { ApiError } from "../../api";
import { fakeApi, fakeSession, user } from "../../testing/fakes";

function open(path: string, api = fakeApi()) {
  window.history.replaceState(null, "", path);
  render(<App session={fakeSession("admin@example.com", "admin")} api={api} />);
  return api;
}
const button = (name: string) => screen.findByRole("button", { name });
const choose = async (role: string) =>
  userEvent.selectOptions(await screen.findByLabelText("Role"), role);

test("the list says who may do what, and goes on", async () => {
  const api = fakeApi();
  const signedIn = user({
    user_id: "a/b",
    email: "admin2@example.com",
    role: "admin",
    claim_types: [],
    last_sign_in_at: "2026-12-22T10:00:00Z",
  });
  api.listUsers
    .mockResolvedValueOnce({ items: [user()], next_cursor: "next" })
    .mockResolvedValueOnce({ items: [signedIn], next_cursor: null });
  open("/admin/users", api);
  await userEvent.click(await button("Show more"));
  await screen.findByText("admin2@example.com");
  expect(api.listUsers.mock.calls).toEqual([[undefined], ["next"]]);
  const rows = within(screen.getByRole("table", { name: "Users" })).getAllByRole("row");
  const cells = rows.slice(1).map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent),
  );
  expect(cells).toEqual([
    ["alex.sample@example.com", "Adjudicator: Dental", "Never"],
    ["admin2@example.com", "Admin", expect.stringContaining("Dec 22, 2026")],
  ]);
  const link = screen.getByRole("link", { name: "admin2@example.com" });
  expect(link.getAttribute("href")).toBe("/admin/users/a%2Fb");
  expect(screen.queryByRole("button", { name: "Show more" })).toBeNull();
});

test("a change shows old and new and is saved only after a yes", async () => {
  const api = open("/admin/users/user-1");
  api.changeAccess.mockResolvedValueOnce(user({ claim_types: ["DENTAL", "OPTICAL"] }));
  expect(((await button("Continue")) as HTMLButtonElement).disabled).toBe(true); // nothing changed yet
  await userEvent.click(screen.getByLabelText("Optical"));
  await userEvent.click(await button("Continue"));
  const form = screen.getByRole("form", { name: "Change access" });
  expect(form.textContent).toContain("BeforeAdjudicator: DentalAfterAdjudicator: Dental, Optical");
  expect(form.textContent).toContain("at the next sign-in, or within an hour");
  expect(api.changeAccess).not.toHaveBeenCalled();
  await userEvent.click(await button("Yes, change access"));
  expect(api.changeAccess).toHaveBeenCalledWith("user-1", {
    role: "adjudicator",
    claim_types: ["DENTAL", "OPTICAL"],
    expected: { role: "adjudicator", claim_types: ["DENTAL"] },
  });
  expect(await screen.findByText(/^Saved\./)).toBeDefined();
});

test("taking access away is said before, and groups go with the role", async () => {
  const api = open("/admin/users/user-1");
  await choose("claimant");
  expect(screen.queryByLabelText("Dental")).toBeNull();
  await userEvent.click(await button("Continue"));
  expect(screen.getByText(/has to sign in again/)).toBeDefined();
  await userEvent.click(await button("Yes, change access"));
  expect(api.changeAccess.mock.calls[0]?.[1]).toMatchObject({ role: "claimant", claim_types: [] });
});

test("an adjudicator without a group is possible, with a warning", async () => {
  open("/admin/users/user-1");
  await userEvent.click(await screen.findByLabelText("Dental"));
  expect(screen.getByText("Without a group, this person will not see any claims.")).toBeDefined();
  expect(((await button("Continue")) as HTMLButtonElement).disabled).toBe(false);
});

test("nobody gets a form for themselves", async () => {
  const api = fakeApi();
  api.getUser.mockResolvedValueOnce(user({ own: true, role: "admin", claim_types: [] }));
  open("/admin/users/user-1", api);
  expect(await screen.findByText(/You cannot change your own access/)).toBeDefined();
  expect(screen.queryByRole("form", { name: "Change access" })).toBeNull();
});

test("if somebody else was faster, the page shows the new values", async () => {
  const api = open("/admin/users/user-1");
  api.changeAccess.mockRejectedValueOnce(new ApiError(409, "ACCESS_CHANGED"));
  await choose("admin");
  await userEvent.click(await button("Continue"));
  api.getUser.mockResolvedValueOnce(user({ claim_types: ["MEDICAL"] }));
  await userEvent.click(await button("Yes, change access"));
  expect(await screen.findByText("Adjudicator: Medical")).toBeDefined();
  expect(screen.getByText(/These are the new values/)).toBeDefined();
});

test("the changes tell who, what and how it ended", async () => {
  const api = fakeApi();
  const change = {
    changed_by: "admin@example.com",
    old: { role: "claimant" as const, claim_types: [] },
    new: { role: "adjudicator" as const, claim_types: ["DENTAL" as const] },
    at: "2026-12-22T10:00:00Z",
  };
  api.getUser.mockResolvedValueOnce(
    user({
      changes: [
        { ...change, status: "STARTED", at: "2026-12-22T12:00:00Z" },
        { ...change, status: "FAILED", at: "2026-12-22T11:00:00Z" },
        { ...change, status: "DONE", old: null },
      ],
    }),
  );
  open("/admin/users/user-1", api);
  const list = await screen.findByRole("list", { name: "Changes" });
  const [first, second, third] = within(list).getAllByRole("listitem");
  expect(first?.textContent).toContain("Claimant → Adjudicator: Dental");
  expect(first?.textContent).toContain("Not confirmed");
  expect(second?.textContent).toContain("This change failed");
  expect(third?.textContent).toMatch(/Created as Adjudicator: Dental.*by admin@example.com/);
  // Not confirmed: the same access may be saved again.
  expect(((await button("Continue")) as HTMLButtonElement).disabled).toBe(false);
});

test("a new user: the first password is shown once, and leaving is asked about", async () => {
  const api = open("/admin/users/new");
  const confirm = vi.fn(() => false);
  vi.stubGlobal("confirm", confirm);
  await userEvent.type(await screen.findByLabelText("Email"), " alex.sample@example.com ");
  await choose("adjudicator");
  await userEvent.click(screen.getByLabelText("Dental"));
  await userEvent.click(await button("Create user"));
  expect(api.createUser).toHaveBeenCalledWith({
    email: "alex.sample@example.com",
    role: "adjudicator",
    claim_types: ["DENTAL"],
  });
  expect(await screen.findByText("sample-first-password-1")).toBeDefined();
  expect(screen.queryByRole("alert")).toBeNull();
  await userEvent.click(screen.getByRole("link", { name: "Open the user" }));
  expect(confirm).toHaveBeenCalledOnce();
  expect(screen.getByText("sample-first-password-1")).toBeDefined(); // still here
  await userEvent.click(screen.getByLabelText("I have noted the password"));
  await userEvent.click(screen.getByRole("link", { name: "Open the user" }));
  expect(await screen.findByRole("heading", { name: "User" })).toBeDefined();
  expect(document.body.textContent).not.toContain("sample-first-password-1");
});

test("a user without the role is said clearly", async () => {
  const api = open("/admin/users/new");
  api.createUser.mockResolvedValueOnce({
    user: user({ role: "claimant", claim_types: [] }),
    first_password: "sample-first-password-1",
    access_set: false,
  });
  await userEvent.type(await screen.findByLabelText("Email"), "a@example.com");
  await userEvent.click(await button("Create user"));
  expect((await screen.findByRole("alert")).textContent).toContain("the role could not be set");
  expect(screen.getByText("sample-first-password-1")).toBeDefined();
});

test.each([
  [new ApiError(409, "EMAIL_IN_USE"), "already exists"],
  [new ApiError(422, "VALIDATION_FAILED", [{ field: "email", message: "x" }]), "name@example.com"],
])("a wrong address is explained beside the field: %s", async (problem, words) => {
  const api = open("/admin/users/new");
  api.createUser.mockRejectedValueOnce(problem);
  const email = await screen.findByLabelText("Email");
  await userEvent.type(email, "a@example.com");
  await userEvent.click(await button("Create user"));
  expect((await screen.findByText(new RegExp(words))).id).toBe("email-error");
  expect(email.getAttribute("aria-invalid")).toBe("true");
});
