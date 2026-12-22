import { CircleAlert, RotateCcw, Trash2, Wrench } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { type Api, ApiError, type FailureDetails } from "../../api";
import { Button } from "../../components/ui/button";
import { Label } from "../../components/ui/label";
import { Textarea } from "../../components/ui/textarea";
import { ErrorBox, Loading, moment, NotFound, Page } from "../../parts";
import { Link } from "../../router";
import { BackLink, History, Section } from "../claims/ClaimPage";
import { EVENTS, now } from "./failure-words";

const ASK_AGAIN = 2000; // milliseconds, as long as the service has work to do

export function FailurePage({ api, failureId }: { api: Api; failureId: string }) {
  const [failure, setFailure] = useState<FailureDetails>();
  const [error, setError] = useState<unknown>();

  const load = useCallback(() => {
    api.getFailure(failureId).then(
      (found) => {
        setError(undefined);
        setFailure(found);
      },
      (problem) => setError(problem),
    );
  }, [api, failureId]);
  useEffect(load, [load]);

  const working = failure && (failure.requested !== null || failure.state === "REPLAYED");
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(load, ASK_AGAIN);
    return () => clearInterval(timer);
  }, [working, load]);

  if (error instanceof ApiError && error.status === 404) return <NotFound />;
  return (
    <Page title="Failed event" description={failure?.source_topic}>
      {/* There from the start, so that screen readers hear each change. */}
      <p role="status" className="announcement mt-0 mb-4 text-lg font-semibold">
        {failure && now(failure)}
      </p>
      {error !== undefined && (
        <ErrorBox error={error}>
          <Button onClick={load}>Try again</Button>
        </ErrorBox>
      )}
      {!failure && error === undefined && <Loading />}
      {failure && (
        <div className="space-y-6">
          <Section title="What failed" icon={<CircleAlert aria-hidden="true" />}>
            <dl className="details">
              <dt>Service</dt>
              <dd>{failure.service}</dd>
              <dt>Claim</dt>
              <dd>
                {failure.claim_id ? (
                  <Link href={`/reviews/${failure.claim_id}`}>
                    <code>{failure.claim_id}</code>
                  </Link>
                ) : (
                  "Not known"
                )}
              </dd>
              <dt>Error</dt>
              <dd>{failure.error_type}</dd>
              <dt>Error text</dt>
              <dd className="note">{failure.error_message}</dd>
              <dt>Attempts</dt>
              <dd>{failure.attempts}</dd>
              <dt>First failed</dt>
              <dd>{moment(failure.failed_at)}</dd>
              {failure.next_attempt_at && (
                <>
                  <dt>Next attempt</dt>
                  <dd>{moment(failure.next_attempt_at)}</dd>
                </>
              )}
            </dl>
          </Section>
          {failure.state === "OPEN" && failure.requested === null && (
            <Repair api={api} failure={failure} done={setFailure} taken={load} />
          )}
          <History>
            {failure.history.map((entry) => (
              <li key={entry.at + entry.event}>
                <span className="font-medium">{EVENTS[entry.event]}</span>{" "}
                <span className="text-sm text-muted-foreground">
                  {moment(entry.at)}
                  {entry.by && ` by ${entry.by}`}
                </span>
                {entry.error_type && <span className="block text-sm">{entry.error_type}</span>}
                {entry.note && <p className="note">{entry.note}</p>}
              </li>
            ))}
          </History>
        </div>
      )}
      <BackLink href="/admin/failures">Back to the failed events</BackLink>
    </Page>
  );
}

function Repair(props: {
  api: Api;
  failure: FailureDetails;
  done: (failure: FailureDetails) => void;
  /** Somebody else was faster. */
  taken: () => void;
}) {
  const [note, setNote] = useState("");
  const [wrong, setWrong] = useState<string>();
  const [discarding, setDiscarding] = useState(false);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  /** The note is needed for both. Says whether it is there. */
  function noted() {
    const missing = note.trim() === "" ? "Say why, for example what was repaired." : undefined;
    setWrong(missing);
    if (missing) document.getElementById("note")?.focus();
    return !missing;
  }

  async function ask(action: "REPLAY" | "DISCARD") {
    if (!noted()) return;
    setBusy(true);
    setError(undefined);
    try {
      props.done(await props.api.requestFailureAction(props.failure.failure_id, action, note));
    } catch (problem) {
      setError(problem);
      setBusy(false);
      if (problem instanceof ApiError && problem.code === "NOT_OPEN") props.taken();
    }
  }

  return (
    <Section title="Repair" id="repair" icon={<Wrench aria-hidden="true" />}>
      <form
        className="space-y-4"
        aria-labelledby="repair"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          ask(discarding ? "DISCARD" : "REPLAY");
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="note">Note</Label>
          <p className="hint m-0">Replay only after the cause is repaired.</p>
          <Textarea
            id="note"
            rows={2}
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            aria-describedby="note-error"
            aria-invalid={wrong !== undefined}
          />
          <p className="field-error" id="note-error" role="alert">
            {wrong}
          </p>
        </div>
        {error !== undefined && <ErrorBox error={error} />}
        {discarding ? (
          <div className="space-y-3">
            <p className="m-0 font-medium">
              A discarded event is never tried again. A claim that waits for it stays stuck.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button key="yes" type="submit" variant="destructive" autoFocus disabled={busy}>
                Yes, discard it
              </Button>
              <Button
                key="no"
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setDiscarding(false)}
              >
                Go back
              </Button>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Button key="replay" type="submit" variant="lime" disabled={busy}>
              <RotateCcw aria-hidden="true" />
              Replay
            </Button>
            <Button
              key="discard"
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => noted() && setDiscarding(true)}
            >
              <Trash2 aria-hidden="true" />
              Discard
            </Button>
          </div>
        )}
      </form>
    </Section>
  );
}
