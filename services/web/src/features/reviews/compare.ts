/** What the AI read, next to what the claimant entered. The AI report is untrusted data: read every field with care. */
import type { ReviewClaim } from "../../api";
import { day, money } from "../../parts";

export type LineItem = { description: string; amount_cents: number };
export type Facts = {
  has_valid_invoice: boolean | undefined;
  suspicious_content: boolean | undefined;
  confidence: number | undefined;
  notes: string | undefined;
  line_items: LineItem[];
  model: string | undefined;
  prompt_version: string | undefined;
};
export type Comparison = {
  field: "provider_name" | "service_date" | "invoice_total_cents" | "currency";
  label: string;
  claimed: string;
  found: string;
  differs: boolean;
};

const NOT_FOUND = "Not found";
const text = (value: unknown) => (typeof value === "string" ? value : undefined);
const flag = (value: unknown) => (typeof value === "boolean" ? value : undefined);
const cents = (value: unknown) =>
  Number.isSafeInteger(value) && (value as number) >= 0 ? (value as number) : undefined;

export function isDay(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

const sameName = (a: string, b: string) => {
  const plain = (name: string) => name.trim().replace(/\s+/g, " ").toLowerCase();
  return plain(a) === plain(b);
};

/** The facts this page shows beside the comparison. Anything of the wrong kind becomes "unknown". */
export function readFacts(raw: Record<string, unknown> | null): Facts | undefined {
  if (!raw) return undefined;
  const confidence = raw.confidence;
  const items = Array.isArray(raw.line_items) ? raw.line_items : [];
  return {
    has_valid_invoice: flag(raw.has_valid_invoice),
    suspicious_content: flag(raw.suspicious_content),
    confidence:
      typeof confidence === "number" && confidence >= 0 && confidence <= 1 ? confidence : undefined,
    notes: text(raw.notes),
    line_items: items.flatMap((item: unknown) => {
      const { description, amount_cents } = (item ?? {}) as Record<string, unknown>;
      return typeof item === "object" &&
        typeof description === "string" &&
        Number.isSafeInteger(amount_cents)
        ? [{ description, amount_cents: amount_cents as number }]
        : [];
    }),
    model: text(raw.model),
    prompt_version: text(raw.prompt_version),
  };
}

export function compare(claim: ReviewClaim, raw: Record<string, unknown>): Comparison[] {
  const provider = text(raw.provider_name);
  const date = text(raw.service_date);
  const total = cents(raw.invoice_total_cents);
  const currency = text(raw.currency);
  const known = (value: string | undefined) => (value ? value : undefined);
  return [
    {
      field: "provider_name",
      label: "Provider",
      claimed: claim.provider_name,
      found: known(provider) ?? NOT_FOUND,
      differs: !provider || !sameName(provider, claim.provider_name),
    },
    {
      field: "service_date",
      label: "Date of service",
      claimed: day(claim.service_date),
      found: date && isDay(date) ? day(date) : NOT_FOUND,
      differs: date !== claim.service_date,
    },
    {
      field: "invoice_total_cents",
      label: "Amount",
      claimed: money(claim.amount_cents),
      found: total === undefined ? NOT_FOUND : money(total),
      differs: total !== claim.amount_cents,
    },
    {
      field: "currency",
      label: "Currency",
      claimed: claim.currency,
      found: known(currency) ?? NOT_FOUND,
      differs: currency !== claim.currency,
    },
  ];
}
