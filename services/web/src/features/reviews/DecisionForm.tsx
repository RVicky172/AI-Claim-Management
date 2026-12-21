/** A person's decision and their feedback on the AI. The API checks it all again; this only helps to get it right. */
import { type FormEvent, type ReactNode, useRef, useState } from "react";
import { type Api, ApiError, type FieldProblem, type ReviewClaim } from "../../api";
import { ErrorBox } from "../../parts";
import { type DecisionDraft, emptyDraft, FIELDS, toDecision, type Verdict } from "./check-decision";

const VERDICTS: [Verdict, string][] = [
  ["CORRECT", "Correct"],
  ["PARTLY_CORRECT", "Partly correct"],
  ["INCORRECT", "Incorrect"],
];
/** An API field name as an element ID: "ai_feedback.corrections.0.field" → "ai_feedback-corrections-0-field". */
const idOf = (field: string) => field.replaceAll(".", "-");

interface Props {
  api: Api;
  claim: ReviewClaim;
  done: (claim: ReviewClaim) => void;
  /** Someone else decided first. */
  taken: () => void;
}

export function DecisionForm({ api, claim, done, taken }: Props) {
  const [draft, setDraft] = useState<DecisionDraft>(emptyDraft);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const set = (part: Partial<DecisionDraft>) => setDraft({ ...draft, ...part });
  const setFix = (i: number, part: Partial<DecisionDraft["corrections"][number]>) =>
    set({ corrections: draft.corrections.map((fix, j) => (j === i ? { ...fix, ...part } : fix)) });

  function show(problems: FieldProblem[]) {
    setErrors(Object.fromEntries(problems.map((p) => [idOf(p.field), p.message])));
    const ids = new Set(problems.map((p) => idOf(p.field)));
    const first = [...(form.current?.querySelectorAll<HTMLElement>("[id]") ?? [])].find((el) =>
      ids.has(el.id),
    );
    first?.focus();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFailure(undefined);
    const { problems, decision } = toDecision(claim, draft);
    show(problems);
    if (!decision) return;
    setBusy(true);
    try {
      done(await api.decideClaim(claim.claim_id, decision));
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === "ALREADY_REVIEWED") taken();
      else if (problem instanceof ApiError && problem.status === 422 && problem.fields.length > 0)
        show(problem.fields);
      else setFailure(problem);
    }
    setBusy(false);
  }

  const described = (id: string) => ({
    "aria-describedby": `${id}-error`,
    "aria-invalid": id in errors,
  });
  const error = (id: string) => (
    <p className="field-error" id={`${id}-error`} role="alert">
      {errors[id]}
    </p>
  );

  return (
    <form
      ref={form}
      className="narrow"
      aria-labelledby="your-decision"
      onSubmit={submit}
      noValidate
    >
      <h2 id="your-decision">Your decision</h2>
      <fieldset>
        <legend>Outcome</legend>
        <Radio
          name="outcome"
          id="outcome"
          checked={draft.outcome === "APPROVED"}
          change={() => set({ outcome: "APPROVED" })}
          extra={described("outcome")}
        >
          Approve
        </Radio>
        <Radio
          name="outcome"
          checked={draft.outcome === "REJECTED"}
          change={() => set({ outcome: "REJECTED" })}
          extra={described("outcome")}
        >
          Reject
        </Radio>
        {error("outcome")}
      </fieldset>
      {draft.outcome === "APPROVED" && (
        <div className="field">
          <label htmlFor="approved_amount_cents">Approved amount in US dollars</label>
          <p className="small">At most the claimed amount</p>
          <input
            id="approved_amount_cents"
            inputMode="decimal"
            value={draft.amount}
            onChange={(event) => set({ amount: event.target.value })}
            {...described("approved_amount_cents")}
          />
          {error("approved_amount_cents")}
        </div>
      )}
      <div className="field">
        <label htmlFor="note">Note</label>
        <p className="small">Why. Kept in the history; the claimant never sees it.</p>
        <textarea
          id="note"
          rows={3}
          value={draft.note}
          onChange={(event) => set({ note: event.target.value })}
          {...described("note")}
        />
        {error("note")}
      </div>
      {claim.assessment !== null && (
        <fieldset>
          <legend>The AI was</legend>
          {VERDICTS.map(([verdict, label], i) => (
            <Radio
              key={verdict}
              name="verdict"
              id={i === 0 ? "ai_feedback" : undefined}
              checked={draft.verdict === verdict}
              change={() =>
                set({ verdict, corrections: verdict === "CORRECT" ? [] : draft.corrections })
              }
              extra={described("ai_feedback")}
            >
              {label}
            </Radio>
          ))}
          {error("ai_feedback")}
          {draft.verdict && draft.verdict !== "CORRECT" && (
            <>
              {draft.corrections.map((fix, i) => {
                const place = `ai_feedback-corrections-${i}`;
                const kind =
                  fix.field in FIELDS ? FIELDS[fix.field as keyof typeof FIELDS].kind : "text";
                return (
                  // biome-ignore lint/suspicious/noArrayIndexKey: rows are named by their place, as the API names them
                  <div className="correction" key={i}>
                    <label htmlFor={`${place}-field`}>Field {i + 1}</label>
                    <select
                      id={`${place}-field`}
                      value={fix.field}
                      onChange={(event) => setFix(i, { field: event.target.value, value: "" })}
                      {...described(`${place}-field`)}
                    >
                      <option value="">Please choose</option>
                      {Object.entries(FIELDS).map(([name, about]) => (
                        <option key={name} value={name}>
                          {about.label}
                        </option>
                      ))}
                    </select>
                    {error(`${place}-field`)}
                    <label htmlFor={`${place}-correct_value`}>Right value {i + 1}</label>
                    {kind === "yes-no" ? (
                      <select
                        id={`${place}-correct_value`}
                        value={fix.value}
                        onChange={(event) => setFix(i, { value: event.target.value })}
                        {...described(`${place}-correct_value`)}
                      >
                        <option value="">Please choose</option>
                        <option value="true">Yes</option>
                        <option value="false">No</option>
                      </select>
                    ) : (
                      <input
                        id={`${place}-correct_value`}
                        type={kind === "date" ? "date" : "text"}
                        inputMode={kind === "money" ? "decimal" : undefined}
                        value={fix.value}
                        onChange={(event) => setFix(i, { value: event.target.value })}
                        {...described(`${place}-correct_value`)}
                      />
                    )}
                    {kind !== "yes-no" && (
                      <p className="small">Leave empty if the document has none.</p>
                    )}
                    {error(`${place}-correct_value`)}
                    <button
                      type="button"
                      className="plain"
                      aria-label={`Remove correction ${i + 1}`}
                      onClick={() =>
                        set({ corrections: draft.corrections.filter((_, j) => j !== i) })
                      }
                    >
                      Remove
                    </button>
                  </div>
                );
              })}
              <button
                type="button"
                id="ai_feedback-corrections"
                className="plain"
                disabled={draft.corrections.length >= Object.keys(FIELDS).length}
                onClick={() =>
                  set({ corrections: [...draft.corrections, { field: "", value: "" }] })
                }
                {...described("ai_feedback-corrections")}
              >
                Add a correction
              </button>
              {error("ai_feedback-corrections")}
            </>
          )}
          <div className="field">
            <label htmlFor="ai_feedback-comment">Comment on the AI (optional)</label>
            <textarea
              id="ai_feedback-comment"
              rows={2}
              value={draft.comment}
              onChange={(event) => set({ comment: event.target.value })}
              {...described("ai_feedback-comment")}
            />
            {error("ai_feedback-comment")}
          </div>
        </fieldset>
      )}
      {failure !== undefined && <ErrorBox error={failure} />}
      <button type="submit" disabled={busy}>
        Save decision
      </button>
    </form>
  );
}

function Radio(props: {
  name: string;
  id?: string;
  checked: boolean;
  change: () => void;
  extra: Record<string, unknown>;
  children: ReactNode;
}) {
  return (
    <label className="choice">
      <input
        type="radio"
        name={props.name}
        id={props.id}
        checked={props.checked}
        onChange={props.change}
        {...props.extra}
      />
      {props.children}
    </label>
  );
}
