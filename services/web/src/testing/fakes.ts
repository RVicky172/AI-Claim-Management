/** A pretended API and session for the page tests. */
import { vi } from "vitest";
import type { Api, Claim, Upload } from "../api";
import type { Session } from "../session";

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
});

export function fakeSession(email?: string) {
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
  };
}

export const pdf = (name = "invoice.pdf", size = 3) =>
  new File(["x".repeat(size)], name, { type: "application/pdf" });
