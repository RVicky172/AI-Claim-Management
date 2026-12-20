/** The limits of a claim, checked before anything is sent. The API checks them again. */
import type { NewClaim } from "../../api";

export const TYPES = { MEDICAL: "Medical", DENTAL: "Dental", OPTICAL: "Optical" } as const;
export const MAX_FILES = 3;
const MIB = 1024 * 1024;
const FILE_TYPES = ["application/pdf", "image/jpeg", "image/png"] as const;
type FileType = (typeof FILE_TYPES)[number];

/** What is in the form: text as it was typed. */
export interface ClaimDraft {
  claim_type: string;
  provider_name: string;
  service_date: string;
  amount: string;
  description: string;
  files: File[];
}

export const EMPTY: ClaimDraft = {
  claim_type: "",
  provider_name: "",
  service_date: "",
  amount: "",
  description: "",
  files: [],
};

export type FieldErrors = Partial<Record<keyof ClaimDraft, string>>;

/** "1,250.5" → 125050. Works with the text, because 180.15 * 100 is not exactly 18015. */
export function toCents(text: string): number | undefined {
  const match = /^\$?\s*(\d{1,3}(?:,\d{3})+|\d{1,12})(?:\.(\d{1,2}))?$/.exec(text.trim());
  if (!match?.[1]) return undefined;
  return Number(match[1].replaceAll(",", "")) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
}

/** Some systems do not tell the browser the type of a file. Then its name has to do. */
export function typeOf(file: File): FileType | undefined {
  const byName = {
    pdf: FILE_TYPES[0],
    jpg: FILE_TYPES[1],
    jpeg: FILE_TYPES[1],
    png: FILE_TYPES[2],
  };
  if (!file.type) {
    return byName[file.name.split(".").pop()?.toLowerCase() as keyof typeof byName];
  }
  return FILE_TYPES.find((type) => type === file.type);
}

/** The day where the claimant is, as 2026-12-31. */
export function dayOf(time: Date): string {
  const two = (value: number) => String(value).padStart(2, "0");
  return `${time.getFullYear()}-${two(time.getMonth() + 1)}-${two(time.getDate())}`;
}

const length = (text: string) => [...text].length; // like the API, which counts an emoji as one

export function checkClaim(draft: ClaimDraft, now: Date): FieldErrors {
  const errors: FieldErrors = {};
  if (!(draft.claim_type in TYPES)) errors.claim_type = "Choose a type.";
  const provider = length(draft.provider_name.trim());
  if (provider < 2 || provider > 120) errors.provider_name = "Enter 2 to 120 characters.";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(draft.service_date)) errors.service_date = "Enter the date.";
  else if (draft.service_date > dayOf(now)) errors.service_date = "The date is in the future.";
  const cents = toCents(draft.amount);
  if (cents === undefined) errors.amount = "Enter an amount such as 180 or 180.50.";
  else if (cents < 1 || cents > 10_000_000) errors.amount = "Enter $0.01 to $100,000.";
  if (length(draft.description) > 500) errors.description = "Enter at most 500 characters.";
  const files = checkFiles(draft.files);
  if (files) errors.files = files;
  return errors;
}

function checkFiles(files: File[]): string | undefined {
  if (files.length === 0) return "Add at least one document.";
  if (files.length > MAX_FILES) return `Add at most ${MAX_FILES} documents.`;
  for (const file of files) {
    if (!typeOf(file)) return `${file.name} is not a PDF, JPEG or PNG file.`;
    if (file.size === 0) return `${file.name} is empty.`;
    if (file.size > 5 * MIB) return `${file.name} is larger than 5 MB.`;
    if (length(file.name) > 120) return "The name of a file is longer than 120 characters.";
  }
  if (files.reduce((sum, file) => sum + file.size, 0) > 10 * MIB) {
    return "All documents together are larger than 10 MB.";
  }
  return undefined;
}

/** Only for a draft without errors. */
export function toRequest(draft: ClaimDraft): NewClaim {
  return {
    claim_type: draft.claim_type as NewClaim["claim_type"],
    provider_name: draft.provider_name.trim(),
    service_date: draft.service_date,
    amount_cents: toCents(draft.amount) as number,
    description: draft.description,
    documents: draft.files.map((file) => ({
      filename: file.name,
      content_type: typeOf(file) as FileType,
      size_bytes: file.size,
    })),
  };
}
