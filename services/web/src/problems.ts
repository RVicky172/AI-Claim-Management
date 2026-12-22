/** Error codes in plain words. */
import { ApiError } from "./api";

const WORDS: Record<string, string> = {
  NETWORK: "We could not reach the server. Please check your connection.",
  UPLOAD_FAILED: "A file could not be sent.",
  UNAUTHENTICATED: "Please sign in again.",
  FORBIDDEN: "You do not have access to this.",
  NOT_FOUND: "This page does not exist, or you cannot see it.",
  VALIDATION_FAILED: "Please check your input.",
  DOCUMENTS_MISSING: "Some files have not arrived yet.",
  DOCUMENT_CONTENT_MISMATCH: "Some files are not what their name says, so the claim was refused.",
  CLAIM_NOT_DRAFT: "This claim was already submitted.",
  CLAIM_NOT_SUBMITTED: "Documents can be opened after the claim is submitted.",
  STORAGE_UNAVAILABLE: "Documents are not available at the moment.",
  DATABASE_UNAVAILABLE: "The service is not available at the moment.",
  CLAIM_NOT_DECIDED: "This claim has no outcome yet. Try again in a moment.",
  ALREADY_REVIEWED: "Someone else has just reviewed this claim.",
  OWN_ACCESS: "You cannot change your own access.",
  ACCESS_CHANGED: "Somebody else has just changed this person's access.",
  USERS_UNAVAILABLE: "Users are not available at the moment. Nothing was changed for certain.",
  NOT_OPEN: "Somebody else has just taken care of this event.",
};

export function inWords(error: unknown): string {
  return (error instanceof ApiError && WORDS[error.code]) || "Something went wrong.";
}

export function traceOf(error: unknown): string | undefined {
  return error instanceof ApiError ? error.traceId : undefined;
}

/** Places of the documents the API complains about: "documents.1" or "documents.1.filename" → 1. */
export function wrongDocuments(error: unknown): number[] {
  if (!(error instanceof ApiError)) return [];
  const places = error.fields.map(({ field }) => /^documents\.(\d+)/.exec(field)?.[1]);
  return [...new Set(places.filter((place) => place !== undefined).map(Number))];
}
