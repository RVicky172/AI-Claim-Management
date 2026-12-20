import { useCallback, useEffect, useState } from "react";
import { type Api, ApiError, type Claim } from "../../api";
import { day, ErrorBox, fileSize, moment, money, NotFound, Page, Status } from "../../parts";
import { Link } from "../../router";
import { TYPES } from "./check-claim";
import { FinishClaim } from "./FinishClaim";

export function ClaimPage({ api, claimId }: { api: Api; claimId: string }) {
  const [claim, setClaim] = useState<Claim>();
  const [error, setError] = useState<unknown>();

  const load = useCallback(() => {
    setError(undefined);
    api.getClaim(claimId).then(setClaim, setError);
  }, [api, claimId]);
  useEffect(load, [load]);

  if (error instanceof ApiError && error.status === 404) return <NotFound />;
  return (
    <Page title="Claim">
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

function Documents({ api, claim }: { api: Api; claim: Claim }) {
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
