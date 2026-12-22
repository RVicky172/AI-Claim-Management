import { ClipboardList, Scale, UserCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { type Api, ApiError, type ReviewClaim } from "../../api";
import { Button } from "../../components/ui/button";
import {
  day,
  ErrorBox,
  Loading,
  moment,
  money,
  NotFound,
  Page,
  Status,
  statusName,
} from "../../parts";
import { BackLink, Documents, History, Section } from "../claims/ClaimPage";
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
    <Page title="Review claim" description={claim && <Status status={claim.status} />}>
      {/* There from the start, so that screen readers watch it. */}
      <p role="status" className="announcement m-0 font-medium">
        {notice}
      </p>
      {error !== undefined && (
        <ErrorBox error={error}>
          <Button onClick={load}>Try again</Button>
        </ErrorBox>
      )}
      {!claim && error === undefined && <Loading />}
      {claim && (
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <div className="space-y-6">
            <Section title="Claim" icon={<ClipboardList aria-hidden="true" />}>
              <dl className="details">
                <dt>Provider</dt>
                <dd>{claim.provider_name}</dd>
                <dt>Type</dt>
                <dd>{TYPES[claim.claim_type]}</dd>
                <dt>Date of service</dt>
                <dd>{day(claim.service_date)}</dd>
                <dt>Amount</dt>
                <dd className="font-semibold tabular-nums">{money(claim.amount_cents)}</dd>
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
            </Section>
            {claim.decision && <Decision claim={claim} decision={claim.decision} />}
            {claim.review && <Review review={claim.review} />}
            <Documents api={api} claim={claim} />
            <History>
              {claim.history.map((entry) => (
                <li key={entry.at + entry.status}>
                  <Status status={entry.status} />{" "}
                  <span className="text-sm text-muted-foreground">{moment(entry.at)}</span>{" "}
                  <span className="text-sm text-muted-foreground">
                    by{" "}
                    {(entry.by === "STAFF" && (entry.actor_name ?? entry.actor)) ||
                      BY[entry.by ?? "SYSTEM"]}
                  </span>
                  {entry.note && <p className="note">{entry.note}</p>}
                </li>
              ))}
            </History>
          </div>
          <div className="space-y-6 lg:sticky lg:top-20">
            <AiResult claim={claim} />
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
          </div>
        </div>
      )}
      <BackLink href="/reviews">Back to the list</BackLink>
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
  return (
    <Section
      title={byPerson ? "Outcome" : "Automatic outcome"}
      id="decision"
      icon={<Scale aria-hidden="true" />}
    >
      <p className="mt-0 mb-4">{decision.summary}</p>
      <dl className="details">
        <dt>Decided</dt>
        <dd>
          {moment(decision.decided_at)} by {byPerson ? "a person" : "the rules"}
        </dd>
        {claim.status === "APPROVED" && (
          <>
            <dt>Approved amount</dt>
            <dd className="font-semibold tabular-nums">{money(decision.approved_amount_cents)}</dd>
          </>
        )}
        {decision.reason_codes.length > 0 && (
          <>
            <dt>Reason codes</dt>
            <dd className="flex flex-wrap gap-1">
              {decision.reason_codes.map((code) => (
                <code key={code}>{code} </code>
              ))}
            </dd>
          </>
        )}
      </dl>
    </Section>
  );
}

function Review({ review }: { review: NonNullable<ReviewClaim["review"]> }) {
  const feedback = review.ai_feedback;
  return (
    <Section title="Review by a person" id="review" icon={<UserCheck aria-hidden="true" />}>
      <dl className="details">
        <dt>Reviewed</dt>
        <dd>
          {moment(review.reviewed_at)} by{" "}
          {review.adjudicator_name ?? <code>{review.adjudicator_id}</code>}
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
                <ul className="my-1 list-disc pl-5">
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
    </Section>
  );
}
