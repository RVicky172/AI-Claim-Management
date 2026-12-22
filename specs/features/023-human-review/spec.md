# 023 — Human Review

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 2 · **Created:** 2026-12-21 · **Owner:** Claims, Adjudication, Web

## Summary

Since 022, every claim gets an outcome, but a claim that needs review stays *in review* forever, because nobody can
review it yet. This feature adds the person who decides. An adjudicator (a staff member, not the adjudicator service)
sees the submitted claims of their groups, opens one with its documents and what the AI reported, and approves or
rejects it with a reason. They also say whether the AI was right, and give the right value for each field it got wrong.
The claimant sees the final outcome. The original AI result is never changed: the person's feedback is stored beside it
in the adjudicator service, so that the AI's accuracy can be measured per model and prompt version. An admin can read
everything but never decide. With this feature, the path through all three roles in `docs/system/03-users-and-access.md` 7.7
works, and Phase 2 is complete.

## User Stories

- **US-1:** As an adjudicator, I want a list of the claims in my groups that wait for a person, oldest first, so that no
  claim waits longer than it must.
- **US-2:** As an adjudicator, I want to see a claim, its documents and what the AI reported on one page, so that I can
  check the AI against the documents.
- **US-3:** As an adjudicator, I want to approve or reject a claim with an amount and a reason, so that the claimant gets
  a final answer.
- **US-4:** As an adjudicator, I want to say where the AI was wrong and what the right value is, so that its mistakes are
  measured.
- **US-5:** As an adjudicator, I want to check a claim the rules already decided, so that I can catch AI mistakes the
  rules did not.
- **US-6:** As a claimant, I want to see the final outcome a person gave, without the AI's details or the person's notes.
- **US-7:** As an admin, I want to see every claim, its AI result and who reviewed it, without being able to decide it.
- **US-8:** As the AI team, I want each piece of feedback stored next to the AI result, model and prompt version it judges.

## Acceptance Criteria

_(unit)_ = small test, part of the 10-second gate. _(045)_ = needs real Kafka, PostgreSQL or a browser, so it waits for
the full test round and stays unticked until then.

### Who may see and decide (table 7.2)

- [x] **AC-1:** The staff list and staff claim page are open to adjudicators and admins only. A claimant gets 403. _(unit)_
- [x] **AC-2:** An adjudicator sees only claims whose type is in their groups; any other claim is 404 on every staff
      endpoint, as if it did not exist. An adjudicator without groups sees an empty list. An admin sees all claim types.
      _(unit)_
- [x] **AC-3:** Drafts never appear for staff: not in the list, and 404 on the claim page. _(unit)_
- [x] **AC-4:** Only an adjudicator may decide. An admin gets 403, a claimant 403. _(unit)_
- [x] **AC-5:** A staff member's own claims never appear in any staff view: not in the staff list, and 404 on the staff
      claim page, on deciding and on opening its documents as staff. They see their own claims only as claimants
      (AR-4, Q5, D-029). _(unit)_
- [x] **AC-6:** Every cell of table 7.2 that this feature touches has a test for "allowed" and for "refused" (AN-2).
      _(unit)_

### The staff list

- [x] **AC-7:** The list shows claim type, provider, service date, amount, status and submitted time, oldest submitted
      first, 20 per page, and continues correctly across pages when new claims arrive. _(unit)_
- [x] **AC-8:** It can be filtered by status (`SUBMITTED`, `NEEDS_REVIEW`, `APPROVED`, `REJECTED`). The web page opens with
      `NEEDS_REVIEW`. _(unit)_
- [x] **AC-9:** A claim already reviewed by a person is marked as such in the list. _(unit)_

### The staff claim page

- [x] **AC-10:** The page shows the claim's fields, its documents (each opens through the existing 5-minute link), its
      history with who made each change, the outcome with every reason code including `SUSPICIOUS_CONTENT`, and the AI
      result exactly as stored, or "No AI result" when there is none. _(unit)_
- [x] **AC-11:** Each AI fact is shown next to what the claimant entered (provider, service date, amount, currency), and
      differences are marked, so that a mismatch is visible at a glance. _(unit)_
- [x] **AC-12:** Text written by the AI or found in a document is shown as plain text, never as markup or a link (it is
      untrusted). _(unit)_

### Deciding

- [x] **AC-13:** An adjudicator can decide a claim in `NEEDS_REVIEW`, `APPROVED` or `REJECTED` that no person has reviewed
      yet. The decision is approve or reject and a note of 3 to 500 characters. An approval needs an amount from $0.01
      up to the claimed amount; a rejection has amount 0. _(unit)_
- [ ] **AC-14:** A claim still `SUBMITTED` cannot be decided: 409. A claim already reviewed by a person: 409. If two
      adjudicators decide the same claim at the same moment, exactly one succeeds and the other gets 409. _(unit; 045
      for two at once against PostgreSQL)_ Unit part proven; two at once waits for 045.
- [x] **AC-15:** When the claim has an AI result, feedback is required: *correct*, *partly correct* or *incorrect*. For
      *correct* the list of corrections is empty; otherwise it has 1 to 10 entries, at most one per field, each with a
      value of the right kind for its field (a date for `service_date`, a whole number of cents for
      `invoice_total_cents`, and so on), and an optional comment up to 500 characters. When there is no AI result,
      feedback must be left out (Q3). Anything else: 422 naming the field. _(unit)_
- [ ] **AC-16:** A decision saves, together or not at all: the new status and outcome (`decided_by` = adjudicator, the
      person's amount, decision time), one review record with who, when, outcome before and after, note and feedback,
      one history entry with the adjudicator's ID and the note, and one `claim.reviewed.v1` event in the outbox. _(unit
      for the content; 045 for all-or-nothing in PostgreSQL)_ Content proven; all-or-nothing waits for 045.
- [x] **AC-17:** The review record, the history and the stored AI result are never changed afterwards. _(unit)_
- [x] **AC-18:** The same request sent twice (a double click) creates one review; the second gets 409 and changes nothing.
      _(unit)_

### What the claimant sees

- [x] **AC-19:** After a review, the claimant's list and claim page show the person's outcome and, for an approval, the
      person's amount. The reason codes are empty and the text is fixed: "A person checked your claim and approved it."
      or "… and rejected it." The claimant never receives the note, the feedback, the reviewer's ID or the earlier
      outcome (Q1, Q2). _(unit)_
- [x] **AC-20:** A claimant's history shows the change as made by *staff*, never by a named or identified person. _(unit)_

### Feedback stored beside the AI result (adjudicator service)

- [x] **AC-21:** When `claim.reviewed.v1` arrives, the adjudicator service stores the verdict, corrections, comment,
      outcome before and after, and review time next to that claim's adjudication, which is not changed. A claim reviewed
      without feedback stores the review with no verdict. _(unit)_
- [x] **AC-22:** The same event again stores nothing new. An event for a claim the adjudicator service never decided, or
      one that does not fit the schema, is set aside as dead and the next one is handled. _(unit)_
- [ ] **AC-23:** The query in `docs/gcp/03-low-level-design.md` 4.12 (share of correct AI results per model and prompt version) runs on the
      stored data and gives the expected counts for a known set of reviews. _(unit: the query is built from the real
      tables; 045: the counts in PostgreSQL)_ Query proven; counts wait for 045.

### The whole path

- [ ] **AC-24:** The path in `docs/system/03-users-and-access.md` 7.7 works in the running local system: sample 05 goes to
      review, `claimant2@` gets "not found", `adjudicator.dental@` does not see it, `adjudicator@` corrects one field and
      approves it, `claimant@` sees *approved* without AI details, `admin@` sees who decided it and cannot change it.
      _(checked once by hand; repeatable test in 045, Q6)_ Walked
      once through the API (28 of 28 checks); the browser click-through and the repeatable test wait for 045.

### When something goes wrong

- [ ] **AC-25:** If Kafka is down when a person decides, the decision is saved and the event is sent when Kafka is back.
      If the adjudication database is down, the feedback consumer waits and continues afterwards. Nothing is lost. _(045)_
- [x] **AC-26:** Logs contain claim ID, review ID, event ID, trace ID and the outcome; never the note, the comment, the
      corrected values, amounts, provider names or user IDs of claimants. _(unit)_

## Non-Functional Requirements

- Staff endpoints answer within the API target of NFR-1 (p95 under 500 ms at 20 requests per second; measured in 041).
- The staff list reads one index-backed query per page; it stays fast with 10,000 claims.
- The new pages work with the keyboard alone and at 360 pixels wide (045 for the browser check).
- No new runtime dependency.
- All fast tests of this repository together stay under 10 seconds.

## Out of Scope

- Ending sessions when access is removed, and checking for that on staff endpoints (AN-4, feature 044).
- Showing staff names or emails instead of user IDs (needs the user list of 044).
- Reviewing a claim a second time, undoing a review, or appeals by the claimant (backlog).
- Assigning claims to a person, locking a claim while someone looks at it, or queues per adjudicator.
- Supervisor, auditor and amount limits per person (backlog).
- Telling the claimant by email (backlog).
- Using the feedback automatically: no retraining, no change to rules. New eval cases are added by hand.
- A report page for AI accuracy; the query in 4.12 is enough for now.

## Open Questions

Number them so answers can be referenced. Each has a proposed answer.

- **Q1** (resolved 2026-12-21: as proposed) What does a claimant see after a person changes an outcome the rules already gave (for
  example, an automatic approval turned into a rejection)? _Answer:_ only the new outcome, with the fixed text of
  AC-19. The history shows both entries, the second by *staff*. The earlier outcome is not explained, and the person's
  note is never shown, because it may name what looked suspicious.
- **Q2** (resolved 2026-12-21: as proposed) Which reason codes does a reviewed claim carry? `ReviewDecision` has none. _Answer:_
  the stored outcome keeps the rules' codes for staff (in the review record's "before"), and the new outcome has an empty
  list. Claimants see the empty list and the fixed text; staff see both. No new code is added to the contract.
- **Q3** (resolved 2026-12-21: as proposed) Must feedback be given on every review, also when confirming an automatic outcome?
  _Answer:_ yes, whenever an AI result exists; that is what makes the accuracy numbers complete. Without an AI result
  (the agent failed) feedback must be left out, and the event carries `ai_feedback: null`.
- **Q4** (resolved 2026-12-21: as proposed) Do the contracts need to change? _Answer:_ backward-compatible additions to
  `claims-api.v1.yaml`, made first as their own change: (a) the staff list items say whether the claim has a review,
  for AC-9; (b) the staff claim carries `may_decide` (true only for an adjudicator, on a claim not yet reviewed and not
  `SUBMITTED`), so that the page hides the form instead of guessing; (c) the review carries `previous_reason_codes`, so
  that staff keep the rules' codes (Q2, AC-10); (d) history entries carry `by` (`CLAIMANT`, `SYSTEM`, `STAFF`) for
  everyone, and `actor` and `note` in staff views only (AC-10, AC-20). (c) and (d) added with the plan (D-029). The API still
  checks everything itself. `claim.reviewed.v1` needs no change.
- **Q5** (resolved 2026-12-21; changed with the plan, D-029) Does an adjudicator's own claim appear in their staff list?
  _Answer:_ no. Staff views show `SUSPICIOUS_CONTENT` and the AI report, which every claimant is denied (022), so a staff
  member's own claims never appear in any staff view, for adjudicators and admins alike. They see them as claimants.
- **Q6** (resolved 2026-12-21: as proposed) The roadmap asks for a test through all three roles, but tests over 10 seconds wait for 045. _Answer:_ as in
  021 and 022, walk the path once by hand in Docker (AC-24) and add the repeatable test to the 045 list.
- **Q7** (resolved 2026-12-21: as proposed) This feature changes three services. _Answer:_ contract change first (Q4), then one task
  group each for claims-api, adjudicator and web, as `specs/workflow.md` asks. The adjudicator part runs as a second
  consumer group `ai-feedback` in the adjudicator service (`docs/gcp/02-high-level-design.md`), not as a new service.

## Changelog

- 2026-12-21 — Created.
- 2026-12-21 — Q1 to Q7 resolved as proposed (D-028). Approved.
- 2026-12-21 — With the plan (D-029): own claims out of all staff views (AC-5, Q5); two more contract additions (Q4);
  AC-23 proof split between unit and 045.
- 2026-12-21 — Plan approved, tasks written. In Progress.
- 2026-12-21 — Implemented. AC-14, AC-16, AC-23 and AC-24 are proven in part; the rest of them and AC-25 wait for 045.
- 2026-12-22 — Staff no longer see claims of their own as claimants: *My claims* is for claimants only (D-054, 044 AC-34).
