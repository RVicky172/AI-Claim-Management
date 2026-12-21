/** A person's decision and their feedback on the AI. The API checks it all again; this only helps to get it right. */

import { Gavel, Plus, Save, X } from "lucide-react";
import { type FormEvent, type ReactNode, useRef, useState } from "react";
import { type Api, ApiError, type FieldProblem, type ReviewClaim } from "../../api";
import { Button } from "../../components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { NativeSelect } from "../../components/ui/native-select";
import { Textarea } from "../../components/ui/textarea";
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
    <Card className="overflow-hidden border-soot">
      <form ref={form} aria-labelledby="your-decision" onSubmit={submit} noValidate>
        <CardHeader className="dark-chrome bg-soot px-5 pt-4 pb-4 text-white">
          <CardTitle id="your-decision" className="flex items-center gap-3">
            <span className="grid size-8 place-items-center rounded-lg bg-lime text-soot [&_svg]:size-4">
              <Gavel aria-hidden="true" />
            </span>
            Your decision
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          <fieldset className="m-0 space-y-2 border-0 p-0">
            <legend className="mb-2 text-sm font-semibold">Outcome</legend>
            <div className="grid grid-cols-2 gap-2">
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
            </div>
            {error("outcome")}
          </fieldset>
          {draft.outcome === "APPROVED" && (
            <div className="space-y-1.5">
              <Label htmlFor="approved_amount_cents">Approved amount in US dollars</Label>
              <p className="hint m-0">At most the claimed amount</p>
              <Input
                id="approved_amount_cents"
                inputMode="decimal"
                value={draft.amount}
                onChange={(event) => set({ amount: event.target.value })}
                {...described("approved_amount_cents")}
              />
              {error("approved_amount_cents")}
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="note">Note</Label>
            <p className="hint m-0">Why. Kept in the history; the claimant never sees it.</p>
            <Textarea
              id="note"
              rows={3}
              value={draft.note}
              onChange={(event) => set({ note: event.target.value })}
              {...described("note")}
            />
            {error("note")}
          </div>
          {claim.assessment !== null && (
            <fieldset className="m-0 space-y-3 rounded-lg border bg-muted/40 p-4">
              <legend className="float-left mb-1 w-full text-sm font-semibold">The AI was</legend>
              <div className="clear-both grid gap-2 sm:grid-cols-3">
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
              </div>
              {error("ai_feedback")}
              {draft.verdict && draft.verdict !== "CORRECT" && (
                <div className="space-y-3">
                  {draft.corrections.map((fix, i) => {
                    const place = `ai_feedback-corrections-${i}`;
                    const kind =
                      fix.field in FIELDS ? FIELDS[fix.field as keyof typeof FIELDS].kind : "text";
                    return (
                      // biome-ignore lint/suspicious/noArrayIndexKey: rows are named by their place, as the API names them
                      <div className="correction space-y-2 rounded-lg border bg-card p-3" key={i}>
                        <div className="grid gap-3 sm:grid-cols-2">
                          <div className="space-y-1.5">
                            <Label htmlFor={`${place}-field`}>Field {i + 1}</Label>
                            <NativeSelect
                              id={`${place}-field`}
                              value={fix.field}
                              onChange={(event) =>
                                setFix(i, { field: event.target.value, value: "" })
                              }
                              {...described(`${place}-field`)}
                            >
                              <option value="">Please choose</option>
                              {Object.entries(FIELDS).map(([name, about]) => (
                                <option key={name} value={name}>
                                  {about.label}
                                </option>
                              ))}
                            </NativeSelect>
                            {error(`${place}-field`)}
                          </div>
                          <div className="space-y-1.5">
                            <Label htmlFor={`${place}-correct_value`}>Right value {i + 1}</Label>
                            {kind === "yes-no" ? (
                              <NativeSelect
                                id={`${place}-correct_value`}
                                value={fix.value}
                                onChange={(event) => setFix(i, { value: event.target.value })}
                                {...described(`${place}-correct_value`)}
                              >
                                <option value="">Please choose</option>
                                <option value="true">Yes</option>
                                <option value="false">No</option>
                              </NativeSelect>
                            ) : (
                              <Input
                                id={`${place}-correct_value`}
                                type={kind === "date" ? "date" : "text"}
                                inputMode={kind === "money" ? "decimal" : undefined}
                                value={fix.value}
                                onChange={(event) => setFix(i, { value: event.target.value })}
                                {...described(`${place}-correct_value`)}
                              />
                            )}
                            {kind !== "yes-no" && (
                              <p className="hint m-0">Leave empty if the document has none.</p>
                            )}
                            {error(`${place}-correct_value`)}
                          </div>
                        </div>
                        <div className="flex justify-end">
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            aria-label={`Remove correction ${i + 1}`}
                            onClick={() =>
                              set({ corrections: draft.corrections.filter((_, j) => j !== i) })
                            }
                          >
                            <X aria-hidden="true" />
                            Remove
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    id="ai_feedback-corrections"
                    disabled={draft.corrections.length >= Object.keys(FIELDS).length}
                    onClick={() =>
                      set({ corrections: [...draft.corrections, { field: "", value: "" }] })
                    }
                    {...described("ai_feedback-corrections")}
                  >
                    <Plus aria-hidden="true" />
                    Add a correction
                  </Button>
                  {error("ai_feedback-corrections")}
                </div>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="ai_feedback-comment">Comment on the AI (optional)</Label>
                <Textarea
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
          <Button type="submit" size="lg" variant="lime" className="w-full" disabled={busy}>
            <Save aria-hidden="true" />
            Save decision
          </Button>
        </CardContent>
      </form>
    </Card>
  );
}

/** A native radio inside a large, clickable box. */
function Radio(props: {
  name: string;
  id?: string;
  checked: boolean;
  change: () => void;
  extra: Record<string, unknown>;
  children: ReactNode;
}) {
  return (
    <label className="choice flex cursor-pointer items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm font-medium transition-colors hover:bg-accent has-checked:border-primary has-checked:bg-secondary has-checked:text-secondary-foreground">
      <input
        type="radio"
        className="size-4 accent-primary"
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
