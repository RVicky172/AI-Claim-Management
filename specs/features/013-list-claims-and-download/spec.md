# 013 — List Claims and Download Documents

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 1 · **Created:** 2026-12-20 · **Owner:** Claims

## Summary

A claimant can create and submit claims, but must know a claim's ID to see it again. With this feature they get a list of
their own claims, newest first, and can look at the documents they sent. Documents come straight from Cloud Storage through
a link that works for 5 minutes. The same link is what adjudicators and admins need later to review a claim, so the rule who
may open a document is completed here. This is the last part of the API that the website (014) needs.

## User Stories

- **US-1:** As a claimant, I want to see all my claims and their status, so that I know where each one stands.
- **US-2:** As a claimant, I want to open a document I sent, to check what I submitted.
- **US-3:** As an adjudicator, I want to open the documents of submitted claims in my groups, and nobody else's.
- **US-4:** As a claimant, I want my documents to stay private: no public address, and no link that works for ever.

## Acceptance Criteria

### The list

- [x] **AC-1:** Given a user with claims in all five statuses, when they ask for the list, then they get exactly their own
      claims, newest first, drafts included. Each one equals what reading that single claim returns. _(integration)_
- [x] **AC-2:** A user without claims gets 200 with an empty list and no `next_cursor`. _(integration)_
- [x] **AC-3:** Given 45 claims, then pages of 20 give 20, 20 and 5 claims, each claim exactly once; `next_cursor` is null only
      on the last page. The same holds if several claims were created at the same moment. _(integration)_
- [x] **AC-4:** Given a claim is created between reading page 1 and page 2, then no claim is repeated or left out of the
      pages that follow. _(integration)_
- [x] **AC-5:** `limit` accepts 1 to 50 and is 20 if left out. 0, 51, text, and a damaged or invented `cursor` give 422 naming
      the field. _(integration)_
- [x] **AC-6:** Adjudicators and admins also get only the claims they made themselves. A cursor taken from another user shows
      none of that user's claims. _(integration)_
- [x] **AC-7:** The number of database queries is the same for 1 and for 50 claims on a page. _(integration)_

### Opening a document

- [x] **AC-8:** Given a submitted claim, when its owner asks for a document, then the answer is 200 with a link and its expiry.
      The link returns the file byte for byte, and asks for it to be shown in the browser under its original name.
      _(unit, e2e)_
- [x] **AC-16:** Given the claim is still a draft, when its owner asks for a document, then the answer is 409
      `CLAIM_NOT_SUBMITTED`. _(integration)_
- [x] **AC-9:** The link is valid for 5 minutes and signed for reading this one file, in exactly the version that was checked at
      submit. Changing file, version, method or time makes the signature invalid. _(unit)_
- [x] **AC-10:** The rule of `docs/system/03-users-and-access.md` 7.2 holds for documents, with a test for each case: the owner; an
      adjudicator if the claim type is in their groups; the admin. Nobody else. _(integration)_
- [x] **AC-11:** Adjudicators and admins never reach the documents of somebody else's draft. _(integration)_
- [x] **AC-12:** "Not yours", an unknown claim, an unknown document, and a document of another claim give the same 404.
      Without a valid token: 401. _(integration)_
- [x] **AC-13:** If signing fails or takes too long, the answer is 503 `STORAGE_UNAVAILABLE` within 5 seconds, and no database
      connection is held meanwhile. Reading and listing claims still work. _(integration)_

### Both

- [x] **AC-14:** No log line contains a link, a file name or a cursor. _(integration)_
- [x] **AC-15:** The contract declares the new 409, 422 and 503 answers before the code uses them, as its own change.
      _(integration)_

## Non-Functional Requirements

- With 1,000 claims of one user among 10,000 in total, a page of 20 takes less than 100 ms at p95 locally, the first as well as
  the last page.
- A download link takes less than 100 ms at p95 locally.
- Still at most 4 database connections per instance.

## Limits of the local test

The storage stand-in ignores signature and expiry, and also the settings for file name and display. Locally we prove that they
are signed correctly; that Cloud Storage obeys them is checked in 032.

## Out of Scope

- The list of claims for adjudicators and admins, and reading other people's claims (023). Only the document link is shared.
- Searching, filtering or sorting the list, and a total count.
- The pages of the website (014).
- The outcome and its reason in the list (022).
- Documents older than 30 days: the storage rule deletes them, and the link then leads to "not found".

## Open Questions

None. Answered by the user on 2026-12-20:

- **Q1** The owner can open a document only after submitting. Before that: 409 `CLAIM_NOT_SUBMITTED`.
- **Q2** A link opens the document in the browser, under its original file name.

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved; Q1 and Q2 answered as proposed. AC-16 added for Q1.
- 2026-12-22 — Staff no longer see claims of their own as claimants: *My claims* is for claimants only (D-054, 044 AC-34).
