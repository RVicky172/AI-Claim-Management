# 011 — Direct Document Upload

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 1 · **Created:** 2026-12-20 · **Owner:** Claims

## Summary

A saved draft describes 1 to 3 documents, but the files cannot be sent yet. With this feature claims-api answers with one
upload address per document. The browser sends each file straight to Cloud Storage, so the API never handles file bytes
(FR-4). An address works for one document, for 10 minutes, and can be asked for again. Checking the files and submitting
the claim follow in 012.

## User Stories

- **US-1:** As a claimant, I want to send my documents right after entering the claim.
- **US-2:** As a claimant, I want to continue after a lost connection or a long break, sending only the files that are
  still missing.
- **US-3:** As a claimant, I want nobody else to be able to add or replace files in my claim.
- **US-4:** As the operator, I want large uploads never to slow down or crash the API, and no key file to look after.

## Acceptance Criteria

### Getting the addresses

- [x] **AC-1:** Given a new claim with 1, 2 or 3 documents, when it is created, then `uploads` has one entry per document,
      in the same order, each with the document ID, `PUT`, the address, the headers to send and the expiry time.
      _(integration)_
- [x] **AC-2:** Each address is valid for 10 minutes; `expires_at` is at most 1 second away from the expiry signed into
      the address. _(unit)_
- [x] **AC-3:** The signature covers the object, the method, the content type, the exact declared size and "only if it does not exist
      yet". Given the test key, the signature is valid; after changing any one of these five, it is not. _(unit)_
- [x] **AC-4:** The address contains the claim and document IDs but not the file name, the user ID or any claim field.
      _(unit)_

### Sending the files

- [x] **AC-5:** Given a created claim, when each sample file is sent to its address with exactly the returned headers, then
      it is stored under `claims/{claim_id}/{document_id}`, byte for byte the same. _(e2e)_
- [x] **AC-6:** A browser page from `http://localhost:5173` may send the file with these headers (CORS preflight).
      _(e2e)_

### Asking again

- [x] **AC-7:** Given a draft with 3 documents of which 1 is uploaded, when new addresses are requested, then the answer is
      200 with the other 2 only. With all 3 uploaded the list is empty. _(integration)_
- [x] **AC-8:** Given the same creation request sent again with its `Idempotency-Key`, then the answer is the same claim with
      fresh addresses for the documents still missing. If the claim is no longer a draft, the list is empty.
      _(integration)_
- [x] **AC-9:** Asking for a claim that is no longer a draft gives 409 `CLAIM_NOT_DRAFT`. _(integration)_
- [x] **AC-10:** Another claimant, an adjudicator or the admin asking for somebody else's draft gets the same 404 as for an
      ID that does not exist. Without a valid token: 401. _(integration)_

### When something fails

- [x] **AC-11:** Given that addresses cannot be signed while a claim is created, then the answer is 503
      `STORAGE_UNAVAILABLE`, and the draft is kept. Repeating the request with the same key later returns that one claim
      with its addresses. _(integration)_
- [x] **AC-12:** Given that storage does not answer, when new addresses are requested, then the answer is 503
      `STORAGE_UNAVAILABLE` within 5 seconds. Reading claims still works and `/health/ready` stays 200. After storage
      returns, requests succeed without a restart. _(integration)_
- [x] **AC-13:** No database connection is held while waiting for storage or for a signature: with storage hanging and 10
      requests for new addresses waiting, reading a claim still takes less than 1 second. _(integration)_

### Safety

- [x] **AC-14:** No log line or error answer contains an upload address, a signature or a file name. _(integration)_
- [x] **AC-15:** The service has no setting for a key file. The key used locally is made up at start and never saved, and
      the service refuses to start on Cloud Run with the local storage setting. _(unit)_
- [x] **AC-16:** The contract declares the 503 answers before the code uses them, as its own change. Real answers match the
      contract. _(integration)_

## Non-Functional Requirements

- Creating a claim with 3 documents and asking for new addresses take less than 150 ms at p95 locally, one request at a
  time.
- Signing and storage calls never block the event loop (Constitution X).
- Still at most 4 database connections per instance. Image under 300 MB.

## Limits of the local test

The local storage stand-in ignores signatures, expiry, size and "only if it does not exist yet" (`infra/local/README.md`).
We therefore prove locally that the address is signed correctly (AC-2, AC-3). That Cloud Storage itself refuses a late,
changed, too large or second upload, and that signing works without a key file, can only be proven on Google Cloud. These
checks are part of 032.

## Out of Scope

- Checking that files arrived and that their content is what it claims to be; submitting (012).
- Downloading (013). The upload form with progress and retry (014).
- The real bucket, its CORS and 30-day rule, and the permission to sign (030).
- Adding, removing or renaming documents of a saved draft. Virus scanning. Limits on the number of drafts per user.

## Open Questions

None. Answered by the user on 2026-12-20:

- **Q1** An address accepts only the exact size the claimant declared. Three files can then never exceed 10 MiB together.
- **Q2** A stored file can never be replaced. After a wrong upload the claimant starts a new claim; the unused draft is
  cleaned up after 30 days. A "replace" button can be a later feature.

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved; Q1 and Q2 answered as proposed.
