import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../../App";
import type { Access } from "../../api";
import type { Role } from "../../session";
import { fakeApi, fakeSession } from "../../testing/fakes";
import { clean, effect, same } from "./access";

const ADDRESSES = [
  "/admin/users",
  "/admin/users/new",
  "/admin/users/user-1",
  "/admin/failures",
  "/admin/failures/failure-1",
];

function open(path: string, role: Role) {
  window.history.replaceState(null, "", path);
  const api = fakeApi();
  render(<App session={fakeSession("someone@example.com", role)} api={api} />);
  return api;
}

test.each([
  ["admin", true],
  ["adjudicator", false],
  ["claimant", false],
] as const)("the admin links for a %s: %s", async (role, shown) => {
  open("/", role);
  await screen.findByText("Sample Medical Clinic");
  for (const name of ["Users", "Failed events"]) {
    expect(screen.queryByRole("link", { name }) !== null).toBe(shown);
  }
});

test.each(
  ADDRESSES.flatMap((path) => [[path, "claimant"] as const, [path, "adjudicator"] as const]),
)("%s shows nothing to a %s", async (path, role) => {
  const api = open(path, role);
  expect(await screen.findByText("You do not have access to this.")).toBeDefined();
  for (const call of Object.values(api)) expect(call).not.toHaveBeenCalled();
});

test.each([
  ["/admin/users", "Users"],
  ["/admin/users/new", "Users"],
  ["/admin/failures/failure-1", "Failed events"],
])("on %s the header marks %s", async (path, name) => {
  open(path, "admin");
  const link = await screen.findByRole("link", { name });
  expect(link.getAttribute("aria-current")).toBe("page");
  expect(
    screen.getByRole("link", { name: "Review claims" }).getAttribute("aria-current"),
  ).toBeNull();
});

test("an unknown admin address is not found", async () => {
  open("/admin/other", "admin");
  expect(await screen.findByRole("heading", { name: "Not found" })).toBeDefined();
});

const adjudicator = (...claim_types: Access["claim_types"]): Access => ({
  role: "adjudicator",
  claim_types,
});
const claimant: Access = { role: "claimant", claim_types: [] };
const admin: Access = { role: "admin", claim_types: [] };

test.each([
  [claimant, admin, false],
  [claimant, adjudicator(), false],
  [adjudicator("DENTAL"), adjudicator("DENTAL", "MEDICAL"), false],
  [adjudicator("DENTAL"), adjudicator("MEDICAL"), true],
  [adjudicator("DENTAL"), admin, true],
  [admin, claimant, true],
])("from %j to %j takes access away: %s", (before, after, lost) => {
  expect(effect(before, after).includes("sign in again")).toBe(lost);
});

test("groups belong to adjudicators only, in one order", () => {
  expect(clean({ role: "admin", claim_types: ["DENTAL"] })).toEqual(admin);
  expect(same(adjudicator("DENTAL", "MEDICAL"), adjudicator("MEDICAL", "DENTAL"))).toBe(true);
  expect(same(adjudicator("DENTAL"), adjudicator())).toBe(false);
});
