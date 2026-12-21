import { useCallback, useEffect, useState } from "react";
import { type Api, ApiError, type ReviewClaim } from "../../api";
import { day, ErrorBox, moment, money, NotFound, Page, Status, statusName } from "../../parts";
import { Link } from "../../router";
import { Documents } from "../claims/ClaimPage";
import { TYPES } from "../claims/check-claim";
import { AiResult } from "./AiResult";
import { FIELDS } from "./check-decision";
import { DecisionForm } from "./DecisionForm";

type Fix = NonNullable<NonNullable<ReviewClaim["review"]>["ai_feedback"]>["corrections"][number];

/** A corrected value in words; the API has checked its kind, but it is still shown as text only. */
function shown(field: Fix["field"], value: Fix["correct_value"]): string {
  if (value === null) return "none";
  const kind = FIELDS[field].kind;
  if (kind === "money" && typeof value === "number") return money(value);
  if (kind === "yes-no" && typeof value === "boolean") return value ? "Yes" : "No";
  if (kind === "date" && typeof value === "string") return day(value);
  return String(value);
}

const VERDICT = {
  CORRECT: "Correct",
  PARTLY_CORRECT: "Partly correct",
  INCORRECT: "Incorrect",
} as const;
const BY = { CLAIMANT: "the claimant", SYSTEM: "the system", STAFF: "staff" } as const;

export function ReviewPage({ api, claimId }: { api: Api; claimId: string }) {
  const [claim, setClaim] = useState<ReviewClaim>();
  const [error, setError] = useState<unknown>();
  const [notice, setNotice] = useState<string>();

  const load = useCallback(() => {
    setError(undefined);
    api.getReviewClaim(claimId).then(setClaim, setError);
  }, [api, claimId]);
  useEffect(load, [load]);

  if (error instanceof ApiError && error.status === 404) return <NotFound />;
  return (
    <Page title="Review claim">
      {/* There from the start, so that screen readers watch it. */}
      <p role="status" className="announcement">
        {notice}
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
            {claim.submitted_at && (
              <>
                <dt>Submitted</dt>
                <dd>{moment(claim.submitted_at)}</dd>
              </>
            )}
            <dt>Claim number</dt>
            <dd>
              <code>{claim.claim_id}</code>
            </dd>
          </dl>
          {claim.decision && <Decision claim={claim} decision={claim.decision} />}
          {claim.review && <Review review={claim.review} />}
          <AiResult claim={claim} />
          <Documents api={api} claim={claim} />
          {claim.may_decide && (
            <DecisionForm
              api={api}
              claim={claim}
              done={setClaim}
              taken={() => {
                setNotice("Someone else has just reviewed this claim.");
                load();
              }}
            />
          )}
          <h2 id="history">History</h2>
          <ol className="history" aria-labelledby="history">
            {claim.history.map((entry) => (
              <li key={entry.at + entry.status}>
                <Status status={entry.status} /> <span className="small">{moment(entry.at)}</span>{" "}
                <span className="small">
                  by {entry.by === "STAFF" && entry.actor ? entry.actor : BY[entry.by ?? "SYSTEM"]}
                </span>
                {entry.note && <p className="note">{entry.note}</p>}
              </li>
            ))}
          </ol>
        </>
      )}
      <p>
        <Link href="/reviews">Back to the list</Link>
      </p>
    </Page>
  );
}

function Decision({
  claim,
  decision,
}: {
  claim: ReviewClaim;
  decision: NonNullable<ReviewClaim["decision"]>;
}) {
  const byPerson = decision.decided_by === "ADJUDICATOR";
  const title = byPerson ? "Outcome" : "Automatic outcome";
  return (
    <section aria-labelledby="decision">
      <h2 id="decision">{title}</h2>
      <p>{decision.summary}</p>
      <dl>
        <dt>Decided</dt>
        <dd>
          {moment(decision.decided_at)} by {byPerson ? "a person" : "the rules"}
        </dd>
        {claim.status === "APPROVED" && (
          <>
            <dt>Approved amount</dt>
            <dd>{money(decision.approved_amount_cents)}</dd>
          </>
        )}
        {decision.reason_codes.length > 0 && (
          <>
            <dt>Reason codes</dt>
            <dd>
              {decision.reason_codes.map((code) => (
                <code key={code}>{code} </code>
              ))}
            </dd>
          </>
        )}
      </dl>
    </section>
  );
}

function Review({ review }: { review: NonNullable<ReviewClaim["review"]> }) {
  const feedback = review.ai_feedback;
  return (
    <section aria-labelledby="review">
      <h2 id="review">Review by a person</h2>
      <dl>
        <dt>Reviewed</dt>
        <dd>
          {moment(review.reviewed_at)} by <code>{review.adjudicator_id}</code>
        </dd>
        <dt>Before</dt>
        <dd>
          {statusName(review.previous_outcome)}{" "}
          {review.previous_reason_codes.map((code) => (
            <code key={code}>{code} </code>
          ))}
        </dd>
        <dt>Note</dt>
        <dd className="note">{review.note}</dd>
        {feedback && (
          <>
            <dt>The AI was</dt>
            <dd>
              {VERDICT[feedback.verdict]}
              {feedback.corrections.length > 0 && (
                <ul>
                  {feedback.corrections.map((fix) => (
                    <li key={fix.field}>
                      {FIELDS[fix.field].label}: {shown(fix.field, fix.correct_value)}
                    </li>
                  ))}
                </ul>
              )}
              {feedback.comment && <p className="note">{feedback.comment}</p>}
            </dd>
          </>
        )}
      </dl>
    </section>
  );
}
