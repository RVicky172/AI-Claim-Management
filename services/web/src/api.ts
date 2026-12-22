/** Every call to the claims API, and sending a file to storage. */
import type { components } from "./api-types";
import type { Session } from "./session";

type Schemas = components["schemas"];
export type Claim = Schemas["Claim"];
export type NewClaim = Schemas["ClaimCreate"];
export type Upload = Schemas["Upload"];
export type ClaimPage = Schemas["ClaimPage"];
/** The contract leaves the AI report open (its shape is set by AI pre-adjudication); read it with care, as untrusted data. */
export type ReviewClaim = Omit<Schemas["ReviewClaim"], "assessment"> & {
  assessment: Record<string, unknown> | null;
};
export type ReviewClaimPage = Schemas["ReviewClaimPage"];
export type ReviewDecision = Schemas["ReviewDecision"];
export type AiFeedback = Schemas["AiFeedback"];
export type StaffStatus = Exclude<Claim["status"], "DRAFT">;
export type Access = Schemas["Access"];
export type User = Schemas["User"];
export type UserDetails = Schemas["UserDetails"];
export type UserCreated = Schemas["UserCreated"];
export type Failure = Schemas["Failure"];
export type FailureDetails = Schemas["FailureDetails"];
export type FailureService = Schemas["FailureService"];
export type FailureState = Schemas["FailureState"];
export type FieldProblem = { field: string; message: string };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly fields: FieldProblem[] = [],
    readonly traceId?: string,
  ) {
    super(code);
  }
}

export interface Api {
  createClaim(claim: NewClaim, key: string): Promise<{ claim: Claim; uploads: Upload[] }>;
  listClaims(cursor?: string): Promise<ClaimPage>;
  getClaim(claimId: string): Promise<Claim>;
  missingUploads(claimId: string): Promise<Upload[]>;
  submitClaim(claimId: string): Promise<Claim>;
  documentUrl(claimId: string, documentId: string): Promise<string>;
  sendFile(upload: Upload, file: File, progress: (percent: number) => void): Promise<void>;
  listReviewClaims(status?: StaffStatus, cursor?: string): Promise<ReviewClaimPage>;
  getReviewClaim(claimId: string): Promise<ReviewClaim>;
  decideClaim(claimId: string, decision: ReviewDecision): Promise<ReviewClaim>;
  listUsers(cursor?: string): Promise<Schemas["UserPage"]>;
  getUser(userId: string): Promise<UserDetails>;
  createUser(user: Schemas["UserCreate"]): Promise<UserCreated>;
  changeAccess(userId: string, change: Schemas["AccessChange"]): Promise<UserDetails>;
  listFailures(filter: {
    service?: FailureService;
    state?: FailureState;
    claim_id?: string;
    cursor?: string;
  }): Promise<Schemas["FailurePage"]>;
  getFailure(failureId: string): Promise<FailureDetails>;
  requestFailureAction(
    failureId: string,
    action: "REPLAY" | "DISCARD",
    note: string,
  ): Promise<FailureDetails>;
}

export function createApi(apiUrl: string, session: Session): Api {
  async function attempt(method: string, path: string, renew: boolean, init: RequestInit) {
    const token = await session.token(renew);
    const headers = { ...init.headers, Authorization: `Bearer ${token ?? ""}` };
    return fetch(`${apiUrl}/v1${path}`, { ...init, method, headers });
  }

  async function call<T>(method: string, path: string, init: RequestInit = {}): Promise<T> {
    let response: Response;
    try {
      response = await attempt(method, path, false, init);
      if (response.status === 401) response = await attempt(method, path, true, init);
    } catch {
      throw new ApiError(0, "NETWORK");
    }
    if (response.ok) return response.json();
    if (response.status === 401) await session.signOut(); // shows the sign-in page
    const problem: Partial<Schemas["Problem"]> = await response.json().catch(() => ({}));
    throw new ApiError(
      response.status,
      problem.code ?? "UNKNOWN",
      problem.errors ?? [],
      problem.trace_id,
    );
  }

  const at = (claimId: string) => `/claims/${encodeURIComponent(claimId)}`;
  const staff = (claimId: string) => `/reviews/claims/${encodeURIComponent(claimId)}`;
  const user = (userId: string) => `/admin/users/${encodeURIComponent(userId)}`;
  const failure = (failureId: string) => `/admin/failures/${encodeURIComponent(failureId)}`;
  const withQuery = (path: string, values: Record<string, string | undefined>) => {
    const query = new URLSearchParams();
    for (const [name, value] of Object.entries(values)) if (value) query.set(name, value);
    return query.size ? `${path}?${query}` : path;
  };
  const json = (body: unknown) => ({
    body: JSON.stringify(body),
    headers: { "Content-Type": "application/json" },
  });
  return {
    createClaim: (claim, key) =>
      call("POST", "/claims", {
        body: JSON.stringify(claim),
        headers: { "Content-Type": "application/json", "Idempotency-Key": key },
      }),
    listClaims: (cursor) =>
      call("GET", cursor ? `/claims?cursor=${encodeURIComponent(cursor)}` : "/claims"),
    getClaim: (claimId) => call("GET", at(claimId)),
    missingUploads: async (claimId) =>
      (await call<{ uploads: Upload[] }>("POST", `${at(claimId)}/upload-urls`)).uploads,
    submitClaim: (claimId) => call("POST", `${at(claimId)}/submit`),
    documentUrl: async (claimId, documentId) =>
      (await call<{ url: string }>("GET", `${at(claimId)}/documents/${documentId}/download-url`))
        .url,
    sendFile,
    listReviewClaims: (status, cursor) =>
      call("GET", withQuery("/reviews/claims", { status, cursor })),
    getReviewClaim: (claimId) => call("GET", staff(claimId)),
    decideClaim: (claimId, decision) => call("POST", `${staff(claimId)}/decision`, json(decision)),
    listUsers: (cursor) => call("GET", withQuery("/admin/users", { cursor })),
    getUser: (userId) => call("GET", user(userId)),
    createUser: (newUser) => call("POST", "/admin/users", json(newUser)),
    changeAccess: (userId, change) => call("POST", `${user(userId)}/access`, json(change)),
    listFailures: (filter) => call("GET", withQuery("/admin/failures", filter)),
    getFailure: (failureId) => call("GET", failure(failureId)),
    requestFailureAction: (failureId, action, note) =>
      call("POST", `${failure(failureId)}/actions`, json({ action, note })),
  };
}

/** With XMLHttpRequest, because fetch cannot report progress. */
function sendFile(upload: Upload, file: File, progress: (percent: number) => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open(upload.method, upload.url);
    for (const [name, value] of Object.entries(upload.headers)) {
      request.setRequestHeader(name, value);
    }
    request.upload.onprogress = (event) => progress(Math.round((event.loaded / event.total) * 100));
    request.onload = () => {
      // 412: it is already there, because an earlier answer got lost. Submitting checks the content.
      if (request.status < 300 || request.status === 412) resolve();
      else reject(new ApiError(request.status, "UPLOAD_FAILED"));
    };
    request.onerror = () => reject(new ApiError(0, "NETWORK"));
    request.send(file);
  });
}
