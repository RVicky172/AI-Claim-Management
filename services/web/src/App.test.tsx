import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "./App";
import { WrongSignIn } from "./session";
import { fakeApi, fakeSession } from "./testing/fakes";

const open = (path: string, email?: string) => {
  window.history.replaceState(null, "", path);
  const session = fakeSession(email);
  const api = fakeApi();
  render(<App session={session} api={api} />);
  return { session, api };
};
async function signIn() {
  const type = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  type("Email address", "sample-user-001@example.com");
  type("Password", "not-a-real-one");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

test.each(["/", "/claims/new", "/claims/claim-1", "/nonsense"])("%s needs signing in", (path) => {
  const { api } = open(path);
  expect(screen.getByRole("heading", { name: "Sign in" })).toHaveProperty(
    "ownerDocument.activeElement.tagName",
    "H1",
  );
  expect(screen.queryByText(/create.*account/i)).toBeNull();
  expect(api.listClaims).not.toHaveBeenCalled();
});

test("after signing in, the address that was asked for opens; signing out clears it", async () => {
  open("/claims/claim-1");
  await signIn();
  expect(await screen.findByText("Sample Medical Clinic")).toBeDefined();
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(screen.getByRole("heading", { name: "Sign in" })).toBeDefined();
  expect(screen.queryByText("Sample Medical Clinic")).toBeNull();
});

test("a wrong sign-in does not say what was wrong, and other failures are not blamed on it", async () => {
  const { session } = open("/");
  session.signIn.mockRejectedValueOnce(new WrongSignIn());
  await signIn();
  expect(screen.getByRole("alert").textContent).toBe("The email address or the password is wrong.");
  session.signIn.mockRejectedValueOnce(new Error("no network"));
  await signIn();
  expect(screen.getByRole("alert").textContent).toContain("not possible at the moment");
});

test("an unknown address says so", () => {
  open("/nonsense", "sample-user-001@example.com");
  expect(screen.getByRole("heading", { name: "Not found" })).toBeDefined();
});

test.each([
  ["adjudicator", true],
  ["admin", true],
  ["claimant", false],
] as const)("the link to staff work for a %s: %s", async (role, shown) => {
  window.history.replaceState(null, "", "/");
  const session = fakeSession("sample-user-001@example.com", role);
  render(<App session={session} api={fakeApi()} />);
  await screen.findByText("Sample Medical Clinic");
  expect(screen.queryByRole("link", { name: "Review claims" }) !== null).toBe(shown);
  expect(screen.queryByRole("link", { name: "My claims" }) !== null).toBe(!shown);
});

test.each([
  ["/", "My claims", "claimant"],
  ["/claims/claim-1", "My claims", "claimant"],
  ["/reviews", "Review claims", "adjudicator"],
] as const)("on %s the header marks %s as the current page", async (path, current, role) => {
  window.history.replaceState(null, "", path);
  render(<App session={fakeSession("sample-user-001@example.com", role)} api={fakeApi()} />);
  const nav = await screen.findByRole("navigation", { name: "Main" });
  await screen.findByRole("link", { name: current });
  const marked = [...nav.querySelectorAll("[aria-current=page]")].map((link) => link.textContent);
  expect(marked).toEqual([current]);
});
