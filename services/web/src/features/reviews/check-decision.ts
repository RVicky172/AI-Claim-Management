/** The form's text, checked with the same limits as the API, and turned into the request body. */
import type { AiFeedback, FieldProblem, ReviewClaim, ReviewDecision } from "../../api";
import { isDay } from "./compare";

export type Verdict = AiFeedback["verdict"];
export type CorrectionDraft = { field: string; value: string };
export type DecisionDraft = {
  outcome: "" | ReviewDecision["outcome"];
  amount: string; // dollars, as typed
  note: string;
  verdict: "" | Verdict;
  corrections: CorrectionDraft[];
  comment: string;
};
export const emptyDraft: DecisionDraft = {
  outcome: "",
  amount: "",
  note: "",
  verdict: "",
  corrections: [],
  comment: "",
};

type Field = AiFeedback["corrections"][number]["field"];
type Value = string | number | boolean | null;

/** The kind of each field: how its text becomes a value, and what to say if it cannot. */
export const FIELDS: Record<
  Field,
  {
    label: string;
    kind: "yes-no" | "text" | "date" | "money";
    read: (text: string) => Value | undefined;
    message: string;
  }
> = {
  has_valid_invoice: {
    label: "Valid invoice",
    kind: "yes-no",
    read: yesNo,
    message: "Choose yes or no",
  },
  suspicious_content: {
    label: "Suspicious content",
    kind: "yes-no",
    read: yesNo,
    message: "Choose yes or no",
  },
  provider_name: {
    label: "Provider",
    kind: "text",
    read: (t) => (!t ? null : t.length >= 2 && t.length <= 120 ? t : undefined),
    message: "A name of 2 to 120 characters, or empty for none",
  },
  service_date: {
    label: "Date of service",
    kind: "date",
    read: (t) => (!t ? null : isDay(t) ? t : undefined),
    message: "A date, or empty for none",
  },
  invoice_total_cents: {
    label: "Invoice total",
    kind: "money",
    read: (t) => (!t ? null : toCents(t)),
    message: "An amount like 180.50, or empty for none",
  },
  currency: {
    label: "Currency",
    kind: "text",
    read: (t) => (!t ? null : /^[A-Z]{3}$/.test(t) ? t : undefined),
    message: "Three capital letters such as USD, or empty for none",
  },
};

function yesNo(text: string): boolean | undefined {
  return text === "true" ? true : text === "false" ? false : undefined;
}

/** "1,250.50" → 125050. Undefined if it is not an amount of dollars and cents. */
export function toCents(text: string): number | undefined {
  const plain = text.replaceAll(",", "").trim();
  if (!/^\d+(\.\d{1,2})?$/.test(plain)) return undefined;
  const [dollars = "0", part = ""] = plain.split(".");
  const value = Number(dollars) * 100 + Number(part.padEnd(2, "0"));
  return Number.isSafeInteger(value) ? value : undefined;
}

const isField = (name: string): name is Field => name in FIELDS;

export function toDecision(
  claim: ReviewClaim,
  draft: DecisionDraft,
): { problems: FieldProblem[]; decision?: ReviewDecision } {
  const problems: FieldProblem[] = [];
  const problem = (field: string, message: string) => problems.push({ field, message });

  if (!draft.outcome) problem("outcome", "Choose approve or reject");
  const amount = toCents(draft.amount);
  if (draft.outcome === "APPROVED" && (!amount || amount > claim.amount_cents)) {
    problem("approved_amount_cents", "From $0.01 up to the claimed amount");
  }
  const note = draft.note.trim();
  if (note.length < 3 || note.length > 500) problem("note", "Write 3 to 500 characters");

  let feedback: AiFeedback | undefined;
  if (claim.assessment === null) {
    if (draft.verdict) problem("ai_feedback", "There is no AI result to judge");
  } else if (!draft.verdict) {
    problem("ai_feedback", "Say whether the AI was right");
  } else {
    const corrections: AiFeedback["corrections"] = [];
    const many = draft.corrections.length;
    if (draft.verdict === "CORRECT" && many > 0) {
      problem("ai_feedback.corrections", "Leave out corrections when the AI was correct");
    } else if (draft.verdict !== "CORRECT" && (many < 1 || many > 10)) {
      problem("ai_feedback.corrections", "Give 1 to 10 corrections");
    } else {
      const seen = new Set<string>();
      for (const [i, { field, value }] of draft.corrections.entries()) {
        const place = `ai_feedback.corrections.${i}`;
        if (!isField(field)) {
          problem(`${place}.field`, "Choose a field");
          continue;
        }
        if (seen.has(field)) {
          problem(`${place}.field`, "Each field at most once");
          continue;
        }
        seen.add(field);
        const read = FIELDS[field].read(value.trim());
        if (read === undefined) problem(`${place}.correct_value`, FIELDS[field].message);
        else corrections.push({ field, correct_value: read });
      }
    }
    const comment = draft.comment.trim();
    if (comment.length > 500) problem("ai_feedback.comment", "At most 500 characters");
    feedback = { verdict: draft.verdict, corrections, ...(comment ? { comment } : {}) };
  }

  if (problems.length > 0 || !draft.outcome) return { problems };
  return {
    problems,
    decision: {
      outcome: draft.outcome,
      ...(draft.outcome === "APPROVED" ? { approved_amount_cents: amount } : {}),
      note,
      ...(feedback ? { ai_feedback: feedback } : {}),
    },
  };
}
