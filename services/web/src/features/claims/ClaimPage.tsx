import { useCallback, useEffect, useState } from "react";
import { type Api, ApiError, type Claim } from "../../api";
import { day, ErrorBox, fileSize, moment, money, NotFound, Page, Status } from "../../parts";
import { Link } from "../../router";
import { TYPES } from "./check-claim";
import { FinishClaim } from "./FinishClaim";
import { useOutcome } from "./use-outcome";

/** Who changed the claim, never which person. */
const BY = { CLAIMANT: "you", SYSTEM: "the system", STAFF: "staff" } as const;

export function ClaimPage({ api, claimId }: { api: Api; claimId: string }) {
  const [claim, setClaim] = useState<Claim>();
  const [error, setError] = useState<unknown>();

  const load = useCallback(() => {
    setError(undefined);
    api.getClaim(claimId).then(setClaim, setError);
  }, [api, claimId]);
  useEffect(load, [load]);
  const { waitedTooLong, announcement } = useOutcome(api, claim, setClaim);

  if (error instanceof ApiError && error.status === 404) return <NotFound />;
  return (
    <Page title="Claim">
      {/* There from the start, so that screen readers watch it. */}
      <p role="status" className="announcement">
        {announcement}
      </p>
      {error !== undefined && (
        <ErrorBox error={error}>
          <button type="button" onClick={load}>
            Try again
          </button>
        </ErrorBox>
      )}
      {!claim && error === undefined && <p role="status">Loading…</p>}
      {claim && (
        <>
          <p>
            <Status status={claim.status} />
          </p>
          {claim.status === "DRAFT" && <FinishClaim api={api} claim={claim} done={setClaim} />}
          {waitedTooLong && <p>This takes longer than usual. Look again later.</p>}
          {claim.decision && <Outcome claim={claim} decision={claim.decision} />}
          <dl>
            <dt>Provider</dt>
            <dd>{claim.provider_name}</dd>
            <dt>Type</dt>
            <dd>{TYPES[claim.claim_type]}</dd>
            <dt>Date of service</dt>
            <dd>{day(claim.service_date)}</dd>
            <dt>Amount</dt>
            <dd>{money(claim.amount_cents)}</dd>
            {claim.description && (
              <>
                <dt>Description</dt>
                <dd>{claim.description}</dd>
              </>
            )}
            <dt>Claim number</dt>
            <dd>
              <code>{claim.claim_id}</code>
            </dd>
          </dl>
          <Documents api={api} claim={claim} />
          <h2>History</h2>
          <ol className="history">
            {claim.history.map((entry) => (
              <li key={entry.at + entry.status}>
                <Status status={entry.status} /> <span className="small">{moment(entry.at)}</span>
                {entry.by && <span className="small"> by {BY[entry.by]}</span>}
              </li>
            ))}
          </ol>
        </>
      )}
      <p>
        <Link href="/">Back to my claims</Link>
      </p>
    </Page>
  );
}

/** Never the reason codes, who decided, or anything the AI wrote. */
function Outcome({ claim, decision }: { claim: Claim; decision: NonNullable<Claim["decision"]> }) {
  return (
    <section aria-labelledby="outcome">
      <h2 id="outcome">Outcome</h2>
      <p>{decision.summary}</p>
      <dl>
        <dt>Decided</dt>
        <dd>{moment(decision.decided_at)}</dd>
        {claim.status === "APPROVED" && (
          <>
            <dt>Approved amount</dt>
            <dd>{money(decision.approved_amount_cents)}</dd>
          </>
        )}
      </dl>
    </section>
  );
}

/** Also on the staff page: the API lets staff open the documents of claims they may see. */
export function Documents({
  api,
  claim,
}: {
  api: Api;
  claim: Pick<Claim, "claim_id" | "status" | "documents">;
}) {
  const [error, setError] = useState<unknown>();

  /** The address works for 5 minutes only, so it is fetched at the click. */
  async function open(documentId: string) {
    setError(undefined);
    const tab = window.open("", "_blank"); // at once, or the browser blocks it
    try {
      const url = await api.documentUrl(claim.claim_id, documentId);
      if (tab) {
        tab.opener = null;
        tab.location.href = url;
      }
    } catch (problem) {
      tab?.close();
      setError(problem);
    }
  }

  return (
    <>
      <h2>Documents</h2>
      <ul className="documents">
        {claim.documents.map((file) => (
          <li key={file.document_id}>
            <span>
              {file.filename} <span className="small">{fileSize(file.size_bytes)}</span>
            </span>
            {claim.status !== "DRAFT" && (
              <button
                type="button"
                className="plain"
                aria-label={`Open ${file.filename} in a new tab`}
                onClick={() => open(file.document_id)}
              >
                Open
              </button>
            )}
          </li>
        ))}
      </ul>
      {error !== undefined && <ErrorBox error={error} />}
    </>
  );
}
