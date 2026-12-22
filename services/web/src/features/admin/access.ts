/** Role and groups in words, and what a change means for the person. */
import type { Access } from "../../api";
import type { Role } from "../../session";
import { TYPES } from "../claims/check-claim";

export const ROLE_NAME: Record<Role, string> = {
  claimant: "Claimant",
  adjudicator: "Adjudicator",
  admin: "Admin",
};
export const GROUPS = Object.keys(TYPES) as Access["claim_types"];

export const NO_GROUPS = "Without a group, this person will not see any claims.";

export function inWords(access: Access): string {
  if (access.role !== "adjudicator") return ROLE_NAME[access.role];
  const groups = access.claim_types.map((type) => TYPES[type]).join(", ");
  return `Adjudicator: ${groups || "no groups"}`;
}

/** Only an adjudicator has groups, and the order does not matter. */
export const clean = ({ role, claim_types }: Access): Access => ({
  role,
  claim_types: role === "adjudicator" ? GROUPS.filter((type) => claim_types.includes(type)) : [],
});

export const same = (a: Access, b: Access) => inWords(clean(a)) === inWords(clean(b));

/** As the API decides it: a lost staff right ends the session, everything else waits for the next token. */
export function effect(before: Access, after: Access): string {
  const lost =
    before.role !== "claimant" &&
    (before.role !== after.role || before.claim_types.some((t) => !after.claim_types.includes(t)));
  return lost
    ? "This takes access away: the person is signed out as staff and has to sign in again."
    : "The person gets this at the next sign-in, or within an hour.";
}
