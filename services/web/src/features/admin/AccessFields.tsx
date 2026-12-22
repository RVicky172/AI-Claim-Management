import { AlertTriangle } from "lucide-react";
import type { Access } from "../../api";
import { Alert, AlertDescription } from "../../components/ui/alert";
import { Label } from "../../components/ui/label";
import { NativeSelect } from "../../components/ui/native-select";
import type { Role } from "../../session";
import { TYPES } from "../claims/check-claim";
import { GROUPS, NO_GROUPS, ROLE_NAME } from "./access";

/** Role, and for an adjudicator the groups. Used for a new user and for a change. */
export function AccessFields({
  access,
  change,
}: {
  access: Access;
  change: (access: Access) => void;
}) {
  const toggle = (type: (typeof GROUPS)[number]) =>
    change({
      ...access,
      claim_types: access.claim_types.includes(type)
        ? access.claim_types.filter((other) => other !== type)
        : [...access.claim_types, type],
    });
  return (
    <>
      <div className="space-y-1.5">
        <Label htmlFor="role">Role</Label>
        <NativeSelect
          id="role"
          value={access.role}
          onChange={(event) => change({ ...access, role: event.target.value as Role })}
        >
          {Object.entries(ROLE_NAME).map(([role, name]) => (
            <option key={role} value={role}>
              {name}
            </option>
          ))}
        </NativeSelect>
      </div>
      {access.role === "adjudicator" && (
        <fieldset className="m-0 border-0 p-0">
          <legend className="mb-2 text-sm font-semibold">Groups</legend>
          <div className="grid gap-2 sm:grid-cols-3">
            {GROUPS.map((type) => (
              <label
                key={type}
                className="flex cursor-pointer items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm font-medium transition-colors hover:bg-accent has-checked:border-primary has-checked:bg-secondary"
              >
                <input
                  type="checkbox"
                  className="size-4 accent-primary"
                  checked={access.claim_types.includes(type)}
                  onChange={() => toggle(type)}
                />
                {TYPES[type]}
              </label>
            ))}
          </div>
          {access.claim_types.length === 0 && (
            <Alert role="status" className="mt-3">
              <AlertTriangle aria-hidden="true" />
              <AlertDescription>{NO_GROUPS}</AlertDescription>
            </Alert>
          )}
        </fieldset>
      )}
    </>
  );
}
