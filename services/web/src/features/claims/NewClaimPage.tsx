import { useState } from "react";
import { type Api, ApiError } from "../../api";
import { day, ErrorBox, fileSize, money, Page } from "../../parts";
import { wrongDocuments } from "../../problems";
import { navigate, useLeaveWarning } from "../../router";
import { ClaimForm } from "./ClaimForm";
import { type ClaimDraft, EMPTY, type FieldErrors, TYPES, toCents, toRequest } from "./check-claim";
import { Progress } from "./Progress";
import { type Step, sendClaim } from "./send-claim";

/** Form, summary and sending are one page, so going back keeps everything, the files included. */
export function NewClaimPage({ api }: { api: Api }) {
  const [draft, setDraft] = useState<ClaimDraft>(EMPTY);
  const [view, setView] = useState<"form" | "summary" | "sending">("form");
  const [refused, setRefused] = useState<FieldErrors>({});
  const [key, setKey] = useState("");
  const [step, setStep] = useState<Step>();
  const [error, setError] = useState<unknown>();
  const stopWarning = useLeaveWarning(
    draft === EMPTY ? undefined : "Your claim is not submitted yet. Leave this page?",
  );

  /** "Try again" uses the same key, so the API never saves the claim twice. */
  async function send(claimKey: string) {
    setKey(claimKey);
    setView("sending");
    setError(undefined);
    setStep({ name: "saving" });
    try {
      const claim = await sendClaim(api, toRequest(draft), draft.files, claimKey, setStep);
      stopWarning();
      navigate(`/claims/${claim.claim_id}`);
    } catch (problem) {
      setStep(undefined);
      if (problem instanceof ApiError && problem.code === "VALIDATION_FAILED") {
        backToForm(byField(problem));
      } else setError(problem);
    }
  }

  function backToForm(errors: FieldErrors = {}, files = draft.files) {
    setRefused(errors);
    setDraft({ ...draft, files });
    setError(undefined);
    setView("form");
  }

  if (view === "form") {
    return (
      <Page title="New claim">
        <ClaimForm
          draft={draft}
          change={setDraft}
          refused={refused}
          next={() => setView("summary")}
        />
      </Page>
    );
  }
  if (view === "summary") {
    return (
      <Page title="Check your claim">
        <Summary draft={draft} />
        <p className="card">
          <strong>After submitting, nothing can be changed.</strong> Please check the files too.
        </p>
        <div className="actions">
          <button type="button" onClick={() => send(crypto.randomUUID())}>
            Submit claim
          </button>
          <button type="button" className="plain" onClick={() => backToForm()}>
            Back
          </button>
        </div>
      </Page>
    );
  }
  const filesRefused = error instanceof ApiError && error.code === "DOCUMENT_CONTENT_MISMATCH";
  const wrong = filesRefused ? wrongDocuments(error) : [];
  return (
    <Page title="Sending your claim">
      {step && <Progress step={step} />}
      {error !== undefined && (
        <ErrorBox error={error}>
          {filesRefused ? (
            <>
              <ul>
                {wrong.map((place) => (
                  <li key={place}>{draft.files[place]?.name}</li>
                ))}
              </ul>
              <p>Files cannot be exchanged. Start a new claim with the same details.</p>
              <button
                type="button"
                onClick={() =>
                  backToForm(
                    { files: "Please add the right documents." },
                    draft.files.filter((_, place) => !wrong.includes(place)),
                  )
                }
              >
                Start a new claim with these details
              </button>
            </>
          ) : (
            <button type="button" onClick={() => send(key)}>
              Try again
            </button>
          )}
        </ErrorBox>
      )}
    </Page>
  );
}

/** Fields of the API to fields of the form. */
function byField(error: ApiError): FieldErrors {
  const errors: FieldErrors = {};
  for (const { field, message } of error.fields) {
    const name = field.split(".")[0];
    if (name === "amount_cents") errors.amount = message;
    else if (name === "documents") errors.files = message;
    else if (name && name in EMPTY) errors[name as keyof ClaimDraft] = message;
  }
  return errors;
}

function Summary({ draft }: { draft: ClaimDraft }) {
  return (
    <dl>
      <dt>Provider</dt>
      <dd>{draft.provider_name.trim()}</dd>
      <dt>Type</dt>
      <dd>{TYPES[draft.claim_type as keyof typeof TYPES]}</dd>
      <dt>Date of service</dt>
      <dd>{day(draft.service_date)}</dd>
      <dt>Amount</dt>
      <dd>{money(toCents(draft.amount) ?? 0)}</dd>
      {draft.description && (
        <>
          <dt>Description</dt>
          <dd>{draft.description}</dd>
        </>
      )}
      <dt>Documents</dt>
      {draft.files.map((file, place) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: the same file may be in the list twice
        <dd key={place}>
          {file.name} <span className="small">{fileSize(file.size)}</span>
        </dd>
      ))}
    </dl>
  );
}
