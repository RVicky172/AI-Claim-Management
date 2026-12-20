import { type FormEvent, type ReactNode, useRef, useState } from "react";
import { fileSize } from "../../parts";
import {
  type ClaimDraft,
  checkClaim,
  dayOf,
  type FieldErrors,
  MAX_FILES,
  TYPES,
} from "./check-claim";

interface Props {
  draft: ClaimDraft;
  change: (draft: ClaimDraft) => void;
  /** Problems the API found. */
  refused: FieldErrors;
  next: () => void;
}

export function ClaimForm({ draft, change, refused, next }: Props) {
  const [errors, setErrors] = useState<FieldErrors>(refused);
  const form = useRef<HTMLFormElement>(null);
  const set = (part: Partial<ClaimDraft>) => change({ ...draft, ...part });

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = checkClaim(draft, new Date());
    setErrors(found);
    const first = Object.keys(draft).find((name) => name in found);
    if (first) form.current?.querySelector<HTMLElement>(`#${first}`)?.focus();
    else next();
  }

  const field = (name: keyof ClaimDraft) => ({
    id: name,
    "aria-describedby": `${name}-error`,
    "aria-invalid": name in errors,
  });
  return (
    <form ref={form} className="narrow" onSubmit={submit} noValidate>
      <Field name="claim_type" label="Type" errors={errors}>
        <select
          {...field("claim_type")}
          value={draft.claim_type}
          onChange={(event) => set({ claim_type: event.target.value as ClaimDraft["claim_type"] })}
        >
          <option value="">Please choose</option>
          {Object.entries(TYPES).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </Field>
      <Field name="provider_name" label="Provider" hint="Clinic or practice" errors={errors}>
        <input
          {...field("provider_name")}
          value={draft.provider_name}
          onChange={(event) => set({ provider_name: event.target.value })}
        />
      </Field>
      <Field name="service_date" label="Date of service" errors={errors}>
        <input
          {...field("service_date")}
          type="date"
          max={dayOf(new Date())}
          value={draft.service_date}
          onChange={(event) => set({ service_date: event.target.value })}
        />
      </Field>
      <Field name="amount" label="Amount in US dollars" hint="For example 180.50" errors={errors}>
        <input
          {...field("amount")}
          inputMode="decimal"
          value={draft.amount}
          onChange={(event) => set({ amount: event.target.value })}
        />
      </Field>
      <Field name="description" label="Description (optional)" errors={errors}>
        <textarea
          {...field("description")}
          rows={3}
          value={draft.description}
          onChange={(event) => set({ description: event.target.value })}
        />
      </Field>
      <Field
        name="files"
        label="Documents"
        hint={`1 to ${MAX_FILES} files: PDF, JPEG or PNG, up to 5 MB each and 10 MB together`}
        errors={errors}
      >
        <input
          {...field("files")}
          type="file"
          multiple
          accept=".pdf,.jpg,.jpeg,.png"
          onChange={(event) => {
            set({ files: [...draft.files, ...(event.target.files ?? [])] });
            event.target.value = ""; // so the same file can be chosen again after removing it
          }}
        />
        <ul className="documents">
          {draft.files.map((file, place) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: the same file may be in the list twice
            <li key={place}>
              <span>
                {file.name} <span className="small">{fileSize(file.size)}</span>
              </span>
              <button
                type="button"
                className="plain"
                aria-label={`Remove ${file.name}`}
                onClick={() => set({ files: draft.files.filter((_, i) => i !== place) })}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      </Field>
      <button type="submit">Continue</button>
    </form>
  );
}

function Field(props: {
  name: keyof ClaimDraft;
  label: string;
  hint?: string;
  errors: FieldErrors;
  children: ReactNode;
}) {
  return (
    <div className="field">
      <label htmlFor={props.name}>{props.label}</label>
      {props.hint && <p className="small">{props.hint}</p>}
      {props.children}
      <p className="field-error" id={`${props.name}-error`} role="alert">
        {props.errors[props.name]}
      </p>
    </div>
  );
}
