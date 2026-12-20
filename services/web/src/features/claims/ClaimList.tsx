import { useCallback, useEffect, useState } from "react";
import type { Api, Claim } from "../../api";
import { day, ErrorBox, money, Page, Status } from "../../parts";
import { Link } from "../../router";
import { TYPES } from "./check-claim";

export function ClaimList({ api }: { api: Api }) {
  const [claims, setClaims] = useState<Claim[]>();
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (after?: string) => {
      setBusy(true);
      setError(undefined);
      try {
        const page = await api.listClaims(after);
        setClaims((before) => (after && before ? [...before, ...page.items] : page.items));
        setCursor(page.next_cursor);
      } catch (problem) {
        setError(problem);
      }
      setBusy(false);
    },
    [api],
  );
  useEffect(() => {
    load();
  }, [load]);

  return (
    <Page title="My claims">
      <p>
        <Link href="/claims/new" className="button">
          New claim
        </Link>
      </p>
      {claims?.length === 0 && <p>You have no claims yet. Create your first one.</p>}
      {claims && claims.length > 0 && (
        <ul className="claims">
          {claims.map((claim) => (
            <li key={claim.claim_id}>
              <Link href={`/claims/${claim.claim_id}`}>{claim.provider_name}</Link>
              <span>{money(claim.amount_cents)}</span>
              <span className="small">
                {TYPES[claim.claim_type]} · {day(claim.service_date)}
              </span>
              <Status status={claim.status} />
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
