/** A pretended API and session for the page tests. */
import { vi } from "vitest";
import type { Api, Claim, ReviewClaim, Upload } from "../api";
import type { Role, Session } from "../session";

export const claim = (changes: Partial<Claim> = {}): Claim => ({
  claim_id: "claim-1",
  status: "SUBMITTED",
  currency: "USD",
  claim_type: "MEDICAL",
  provider_name: "Sample Medical Clinic",
  service_date: "2026-11-02",
  amount_cents: 18050,
  description: "",
  documents: [
    {
      document_id: "doc-1",
      filename: "invoice.pdf",
      content_type: "application/pdf",
      size_bytes: 3,
    },
  ],
  history: [{ status: "SUBMITTED", at: "2026-11-03T10:00:00Z" }],
  created_at: "2026-11-03T09:59:00Z",
  ...changes,
});

export const assessment = {
  has_valid_invoice: true,
  provider_name: "Sample Medical Clinic",
  service_date: "2026-11-02",
  line_items: [{ description: "Consultation", amount_cents: 18050 }],
  invoice_total_cents: 18050,
  currency: "USD",
  suspicious_content: false,
  confidence: 0.93,
  notes: "",
  model: "fake",
  prompt_version: "v1",
};

export const reviewClaim = (changes: Partial<ReviewClaim> = {}): ReviewClaim => ({
  ...claim({
    status: "NEEDS_REVIEW",
    decision: {
      approved_amount_cents: 0,
      reason_codes: ["ABOVE_AUTO_APPROVAL_LIMIT"],
      summary: "A person will check your claim.",
      decided_by: "SYSTEM",
      decided_at: "2026-11-03T10:01:00Z",
    },
    history: [
      { status: "SUBMITTED", at: "2026-11-03T10:00:00Z", by: "CLAIMANT", actor: "sample-user-001" },
      { status: "NEEDS_REVIEW", at: "2026-11-03T10:01:00Z", by: "SYSTEM", actor: "system" },
    ],
  }),
  assessment,
  review: null,
  may_decide: true,
  ...changes,
});

export const upload = (documentId = "doc-1"): Upload => ({
  document_id: documentId,
  method: "PUT",
  url: `https://storage.example.com/${documentId}`,
  headers: { "Content-Type": "application/pdf" },
  expires_at: "2026-11-03T10:10:00Z",
});

export const fakeApi = () => ({
  createClaim: vi.fn<Api["createClaim"]>(async () => ({
    claim: claim({ status: "DRAFT" }),
    uploads: [upload()],
  })),
  listClaims: vi.fn<Api["listClaims"]>(async () => ({ items: [claim()], next_cursor: null })),
  getClaim: vi.fn<Api["getClaim"]>(async () => claim()),
  missingUploads: vi.fn<Api["missingUploads"]>(async () => [upload()]),
  submitClaim: vi.fn<Api["submitClaim"]>(async () => claim()),
  documentUrl: vi.fn<Api["documentUrl"]>(async () => "https://storage.example.com/signed"),
  sendFile: vi.fn<Api["sendFile"]>(async () => {}),
  listReviewClaims: vi.fn<Api["listReviewClaims"]>(async () => ({
    items: [{ ...claim({ status: "NEEDS_REVIEW" }), reviewed: false }],
    next_cursor: null,
  })),
  getReviewClaim: vi.fn<Api["getReviewClaim"]>(async () => reviewClaim()),
  decideClaim: vi.fn<Api["decideClaim"]>(async () => reviewClaim({ may_decide: false })),
});

export function fakeSession(email?: string, role: Role = "claimant") {
  let report: (email: string | undefined) => void = () => {};
  return {
    onChange: vi.fn<Session["onChange"]>((listener) => {
      report = listener;
      report(email);
      return () => {};
    }),
    signIn: vi.fn<Session["signIn"]>(async (address) => report(address)),
    signOut: vi.fn<Session["signOut"]>(async () => report(undefined)),
    token: vi.fn<Session["token"]>(async (renew) => (renew ? "new-token" : "old-token")),
    role: vi.fn<Session["role"]>(async () => role),
  };
}

export const pdf = (name = "invoice.pdf", size = 3) =>
  new File(["x".repeat(size)], name, { type: "application/pdf" });
