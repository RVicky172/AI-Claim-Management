import { Send, X } from "lucide-react";
import { type FormEvent, type ReactNode, useRef, useState } from "react";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { NativeSelect } from "../../components/ui/native-select";
import { Textarea } from "../../components/ui/textarea";
import { FileList, FileName } from "./ClaimPage";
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
    <Card>
      <CardContent>
        <form ref={form} className="space-y-5" onSubmit={submit} noValidate>
          <Field name="claim_type" label="Type" errors={errors}>
            <NativeSelect
              {...field("claim_type")}
              value={draft.claim_type}
              onChange={(event) =>
                set({ claim_type: event.target.value as ClaimDraft["claim_type"] })
              }
            >
              <option value="">Please choose</option>
              {Object.entries(TYPES).map(([value, name]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field name="provider_name" label="Provider" hint="Clinic or practice" errors={errors}>
            <Input
              {...field("provider_name")}
              value={draft.provider_name}
              onChange={(event) => set({ provider_name: event.target.value })}
            />
          </Field>
          <Field name="service_date" label="Date of service" errors={errors}>
            <Input
              {...field("service_date")}
              type="date"
              max={dayOf(new Date())}
              value={draft.service_date}
              onChange={(event) => set({ service_date: event.target.value })}
            />
          </Field>
          <Field
            name="amount"
            label="Amount in US dollars"
            hint="For example 180.50"
            errors={errors}
          >
            <Input
              {...field("amount")}
              inputMode="decimal"
              value={draft.amount}
              onChange={(event) => set({ amount: event.target.value })}
            />
          </Field>
          <Field name="description" label="Description (optional)" errors={errors}>
            <Textarea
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
            <Input
              {...field("files")}
              type="file"
              multiple
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={(event) => {
                set({ files: [...draft.files, ...(event.target.files ?? [])] });
                event.target.value = ""; // so the same file can be chosen again after removing it
              }}
            />
            <div className="mt-2">
              <FileList>
                {draft.files.map((file, place) => (
                  // biome-ignore lint/suspicious/noArrayIndexKey: the same file may be in the list twice
                  <li key={place}>
                    <FileName name={file.name} size={file.size} />
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Remove ${file.name}`}
                      onClick={() => set({ files: draft.files.filter((_, i) => i !== place) })}
                    >
                      <X aria-hidden="true" />
                      Remove
                    </Button>
                  </li>
                ))}
              </FileList>
            </div>
          </Field>
          <div className="flex justify-end">
            <Button type="submit" size="lg">
              Continue
              <Send aria-hidden="true" />
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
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
    <div className="space-y-1.5">
      <Label htmlFor={props.name}>{props.label}</Label>
      {props.hint && <p className="hint m-0">{props.hint}</p>}
      {props.children}
      <p className="field-error" id={`${props.name}-error`} role="alert">
        {props.errors[props.name]}
      </p>
    </div>
  );
}
