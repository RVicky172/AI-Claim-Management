import { useCallback, useEffect, useState } from "react";
import type { Api, ReviewClaimPage, StaffStatus } from "../../api";
import { day, ErrorBox, moment, money, Page, Status, statusName } from "../../parts";
import { Link } from "../../router";
import { TYPES } from "../claims/check-claim";

const CHOICES: StaffStatus[] = ["NEEDS_REVIEW", "SUBMITTED", "APPROVED", "REJECTED"];

/** Submitted claims of the staff member's groups, oldest first. Never their own (the API leaves them out). */
export function ReviewList({ api }: { api: Api }) {
  const [status, setStatus] = useState<StaffStatus | "">("NEEDS_REVIEW");
  const [claims, setClaims] = useState<ReviewClaimPage["items"]>();
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (after?: string) => {
      setBusy(true);
      setError(undefined);
      try {
        const page = await api.listReviewClaims(status || undefined, after);
        setClaims((before) => (after && before ? [...before, ...page.items] : page.items));
        setCursor(page.next_cursor);
      } catch (problem) {
        setError(problem);
      }
      setBusy(false);
    },
    [api, status],
  );
  useEffect(() => {
    setClaims(undefined);
    load();
  }, [load]);

  return (
    <Page title="Review claims">
      <p>
        <label htmlFor="status-filter">Show</label>{" "}
        <select
          id="status-filter"
          value={status}
          onChange={(event) => setStatus(event.target.value as StaffStatus | "")}
        >
          {CHOICES.map((choice) => (
            <option key={choice} value={choice}>
              {statusName(choice)}
            </option>
          ))}
          <option value="">All</option>
        </select>
      </p>
      {claims?.length === 0 && <p>No claims here.</p>}
      {claims && claims.length > 0 && (
        <ul className="claims">
          {claims.map((claim) => (
            <li key={claim.claim_id}>
              <Link href={`/reviews/${claim.claim_id}`}>{claim.provider_name}</Link>
              <span>{money(claim.amount_cents)}</span>
              <span className="small">
                {TYPES[claim.claim_type]} · {day(claim.service_date)}
                {claim.submitted_at && <> · Submitted {moment(claim.submitted_at)}</>}
              </span>
              <span>
                <Status status={claim.status} />
                {claim.reviewed && <span className="small"> Reviewed by a person</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
      {error !== undefined && (
        <ErrorBox error={error}>
          <button type="button" onClick={() => load(claims && cursor ? cursor : undefined)}>
            Try again
          </button>
        </ErrorBox>
      )}
      {cursor && error === undefined && (
        <button type="button" className="plain" disabled={busy} onClick={() => load(cursor)}>
          Show more
        </button>
      )}
      {busy && <p role="status">Loading…</p>}
    </Page>
  );
}
