/** Sends a claim: create, send the missing files, submit. Safe to repeat from the start after any failure. */
import type { Api, Claim, NewClaim, Upload } from "../../api";

export type Step =
  | { name: "saving" }
  | { name: "sending"; filename: string; percent: number }
  | { name: "submitting" };
type Report = (step: Step) => void;

/** With the same key, a second call continues with the same claim, and only the missing files are sent. */
export async function sendClaim(
  api: Api,
  request: NewClaim,
  files: File[],
  key: string,
  report: Report,
): Promise<Claim> {
  report({ name: "saving" });
  const { claim, uploads } = await api.createClaim(request, key);
  if (claim.status !== "DRAFT") return claim; // submitted earlier, but the answer got lost
  const byId = new Map(claim.documents.map((document, i) => [document.document_id, files[i]]));
  return sendAndSubmit(api, claim, uploads, byId, report);
}

/** Continues a draft that was left behind. `files` holds the chosen files by document ID. */
export async function finishClaim(
  api: Api,
  claim: Claim,
  files: Map<string, File>,
  report: Report,
): Promise<Claim> {
  return sendAndSubmit(api, claim, await api.missingUploads(claim.claim_id), files, report);
}

async function sendAndSubmit(
  api: Api,
  claim: Claim,
  uploads: Upload[],
  files: Map<string, File | undefined>,
  report: Report,
): Promise<Claim> {
  for (const upload of uploads) {
    const file = files.get(upload.document_id);
    if (!file) continue; // submitting names the file that is missing
    const tell = (percent: number) => report({ name: "sending", filename: file.name, percent });
    tell(0);
    await api.sendFile(upload, file, tell);
  }
  report({ name: "submitting" });
  return api.submitClaim(claim.claim_id);
}
