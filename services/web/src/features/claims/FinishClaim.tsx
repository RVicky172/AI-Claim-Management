import { Send } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import type { Api, Claim } from "../../api";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { ErrorBox, fileSize } from "../../parts";
import { wrongDocuments } from "../../problems";
import { Link, useLeaveWarning } from "../../router";
import { Section } from "./ClaimPage";
import { typeOf } from "./check-claim";
import { Progress } from "./Progress";
import { finishClaim, type Step } from "./send-claim";

type ClaimDocument = Claim["documents"][number];

const isSame = (file: File, document: ClaimDocument) =>
  file.name === document.filename &&
  file.size === document.size_bytes &&
  typeOf(file) === document.content_type;

/** For a draft left behind, for example because the page was closed while files were being sent. */
export function FinishClaim(props: { api: Api; claim: Claim; done: (claim: Claim) => void }) {
  const { api, claim, done } = props;
  const [missing, setMissing] = useState<ClaimDocument[]>();
  const [files, setFiles] = useState(new Map<string, File>());
  const [other, setOther] = useState("");
  const [step, setStep] = useState<Step>();
  const [error, setError] = useState<unknown>();
  useLeaveWarning(step && "Your documents are still being sent. Leave this page?");

  const look = useCallback(
    () =>
      api.missingUploads(claim.claim_id).then((uploads) => {
        const ids = uploads.map((upload) => upload.document_id);
        setMissing(claim.documents.filter((document) => ids.includes(document.document_id)));
      }),
    [api, claim],
  );
  useEffect(() => {
    look().catch(setError);
  }, [look]);

  function choose(document: ClaimDocument, file: File | undefined) {
    const next = new Map(files);
    const good = file && isSame(file, document);
    if (good) next.set(document.document_id, file);
    else next.delete(document.document_id);
    setFiles(next);
    setOther(file && !good ? document.document_id : "");
  }

  async function finish() {
    setError(undefined);
    setStep({ name: "saving" });
    try {
      done(await finishClaim(api, claim, files, setStep));
    } catch (problem) {
      setError(problem);
      setStep(undefined);
      look().catch(() => {}); // some files may have arrived; the first problem is already shown
    }
  }

  const wrong = wrongDocuments(error);
  return (
    <Section title="Finish this claim" className="border-amber-300 bg-amber-50/40">
      <div className="space-y-4">
        <p className="m-0">This claim is not submitted yet. Nobody works on it.</p>
        {missing?.map((document) => (
          <div className="space-y-1.5" key={document.document_id}>
            <Label htmlFor={document.document_id}>
              Choose {document.filename} again ({fileSize(document.size_bytes)})
            </Label>
            <Input
              id={document.document_id}
              type="file"
              disabled={step !== undefined}
              aria-describedby={`${document.document_id}-error`}
              aria-invalid={other === document.document_id}
              onChange={(event) => choose(document, event.target.files?.[0])}
            />
            <p className="field-error" id={`${document.document_id}-error`} role="alert">
              {other === document.document_id &&
                "This is another file. A saved claim cannot be changed; start a new claim for other documents."}
            </p>
          </div>
        ))}
        {error !== undefined && (
          <ErrorBox error={error}>
            {wrong.length > 0 && (
              <p>
                Wrong: {wrong.map((place) => claim.documents[place]?.filename).join(", ")}. Files
                cannot be exchanged. <Link href="/claims/new">Start a new claim</Link>
              </p>
            )}
            {!missing && (
              <Button
                onClick={() => {
                  setError(undefined);
                  look().catch(setError);
                }}
              >
                Try again
              </Button>
            )}
          </ErrorBox>
        )}
        {step && <Progress step={step} />}
        {missing && !step && (
          <>
            <p className="m-0 text-sm text-muted-foreground">
              After submitting, nothing can be changed.
            </p>
            <Button
              disabled={missing.some((document) => !files.has(document.document_id))}
              onClick={finish}
            >
              <Send aria-hidden="true" />
              Submit claim
            </Button>
          </>
        )}
      </div>
    </Section>
  );
}
