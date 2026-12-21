import { ArrowLeft, Send, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { type Api, ApiError } from "../../api";
import { Alert, AlertDescription } from "../../components/ui/alert";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import { day, ErrorBox, money, Page } from "../../parts";
import { wrongDocuments } from "../../problems";
import { navigate, useLeaveWarning } from "../../router";
import { ClaimForm } from "./ClaimForm";
import { FileName } from "./ClaimPage";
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
      <Page title="New claim" description="Tell us what you paid for and add the documents.">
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
        <div className="space-y-5">
          <Card>
            <CardContent>
              <Summary draft={draft} />
            </CardContent>
          </Card>
          <Alert variant="info">
            <TriangleAlert aria-hidden="true" />
            <AlertDescription>
              <p>
                <strong>After submitting, nothing can be changed.</strong> Please check the files
                too.
              </p>
            </AlertDescription>
          </Alert>
          <div className="flex flex-wrap justify-end gap-3">
            <Button variant="outline" onClick={() => backToForm()}>
              <ArrowLeft aria-hidden="true" />
              Back
            </Button>
            <Button onClick={() => send(crypto.randomUUID())}>
              <Send aria-hidden="true" />
              Submit claim
            </Button>
          </div>
        </div>
      </Page>
    );
  }
  const filesRefused = error instanceof ApiError && error.code === "DOCUMENT_CONTENT_MISMATCH";
  const wrong = filesRefused ? wrongDocuments(error) : [];
  return (
    <Page title="Sending your claim">
      {step && (
        <Card>
          <CardContent>
            <Progress step={step} />
          </CardContent>
        </Card>
      )}
      {error !== undefined && (
        <ErrorBox error={error}>
          {filesRefused ? (
            <>
              <ul className="m-0 list-disc pl-5">
                {wrong.map((place) => (
                  <li key={place}>{draft.files[place]?.name}</li>
                ))}
              </ul>
              <p>Files cannot be exchanged. Start a new claim with the same details.</p>
              <Button
                onClick={() =>
                  backToForm(
                    { files: "Please add the right documents." },
                    draft.files.filter((_, place) => !wrong.includes(place)),
                  )
                }
              >
                Start a new claim with these details
              </Button>
            </>
          ) : (
            <Button onClick={() => send(key)}>Try again</Button>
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
    <dl className="details">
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
          <FileName name={file.name} size={file.size} />
        </dd>
      ))}
    </dl>
  );
}
