# 022 — Outcome Saved and Shown

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 2 · **Created:** 2026-12-21 · **Owner:** Claims, Web

## Summary

The adjudicator (021) decides each claim and sends `claim.adjudicated.v1`, but nobody receives it yet, so every claim
stays `SUBMITTED`. This feature closes the loop. claims-worker saves the outcome in the claim, with a history entry. The
claimant sees **approved**, **rejected** or **in review** with a plain reason, and the approved amount. What the AI
reported is kept for staff (023) and never shown to the claimant. A suspicious document is never named to the claimant.
claims-worker also reports claims that stay `SUBMITTED` for too long, because a claim can get stuck without any error.
With this feature, all eight sample claims get their expected result in the running system.

## User Stories

- **US-1:** As a claimant, I want to see the outcome of my claim within a minute of submitting it, without reloading.
- **US-2:** As a claimant, I want a short, plain reason and, if approved, the amount, so that I know what happens next.
- **US-3:** As a claimant whose claim goes to a person, I want to know that a person will check it, but not why it looked
  suspicious.
- **US-4:** As the operator, I want to hear about any claim that stays submitted for too long, so that no claim is
  forgotten.
- **US-5:** As a person reviewing claims (023), I want what the AI reported to be stored with the claim already.
- **US-6:** As the team, I want proof that every sample claim ends as expected in the running system.

## Acceptance Criteria

_(unit)_ = small test, part of the 10-second gate. _(045)_ = needs real Kafka, PostgreSQL or a browser, so it waits for
the full test round and stays unticked until then.

### Saving the outcome

- [x] **AC-1:** When `claim.adjudicated.v1` arrives for a `SUBMITTED` claim, the claim gets the outcome as its status
      (`APPROVED`, `REJECTED` or `NEEDS_REVIEW`), with the approved amount, reason codes, fixed text and decision time
      from the event, decided by `SYSTEM`. _(unit)_
- [x] **AC-2:** The history of the claim gets one entry for the new status, by `system`, at the decision time. _(unit)_
- [x] **AC-3:** What the AI reported is saved with the claim exactly as received, or nothing if the event has none. No
      claimant ever receives it, through any endpoint. _(unit)_
- [ ] **AC-4:** Outcome, history entry and stored AI report are saved together or not at all. _(unit for the order;
      045 with PostgreSQL)_
- [x] **AC-5:** The same event again changes nothing and adds no history entry. _(unit; 045)_
- [x] **AC-6:** An event for a claim that is no longer `SUBMITTED` (already decided, or changed by a person) changes
      nothing and is logged as a warning with claim ID, event ID and the claim's status. A final outcome is never
      overwritten. _(unit)_
- [x] **AC-7:** An event for an unknown claim, or for a claim still in `DRAFT`, is set aside as dead, because it can only
      come from a fault (Q2). _(unit)_
- [x] **AC-8:** An event that does not fit `claim.adjudicated.v1.schema.json` is set aside as dead and the next one is
      handled. Unknown extra fields are ignored. _(unit)_

### Showing the outcome

- [x] **AC-9:** The claimant's list and claim page show the status as *Approved*, *Rejected* or *In review*. The claim
      page also shows the fixed text, the decision date and, for an approval, the approved amount. _(unit)_
- [x] **AC-10:** For a claim decided with `SUSPICIOUS_CONTENT`, the claimant's view of the claim through the API contains
      no reason code at all, only the neutral text "A person will check your claim." Staff views keep the code (023).
      Every other reason code is shown to the claimant as received (Q1). _(unit)_
- [x] **AC-11:** The claim page of a `SUBMITTED` claim checks again by itself every 5 seconds and shows the outcome when it
      arrives, without a reload. It stops checking after 2 minutes, or when the page is left (Q3). _(unit)_
- [x] **AC-12:** The page never shows a reason code, a word written by the AI, or any part of the AI report. _(unit)_
- [ ] **AC-13:** The new parts of the page work with the keyboard alone, and a newly arrived outcome is announced to
      screen readers. _(unit for the announcement; 045 for the rest)_

### Stuck claims

- [x] **AC-14:** Every 5 minutes claims-worker looks for claims that have been `SUBMITTED` for more than 15 minutes, and
      logs one warning `claim_stuck` per such claim, with claim ID and minutes since submitting. Nothing else in the line
      (Q4). _(unit)_
- [x] **AC-15:** One check reports at most 100 claims and then one line with how many more there are, so that an outage
      does not flood the logs. _(unit)_
- [x] **AC-16:** The 15 minutes and the 5 minutes are settings with these defaults. An invalid value stops claims-worker at
      start, naming the setting. _(unit)_
- [x] **AC-17:** The check never changes a claim. _(unit)_

### All samples end as expected

- [ ] **AC-18:** In the running local system, samples 01 to 07 end with the outcome and reason code in their `claim.json`
      within 60 seconds of submitting, and sample 08 is refused at submit. The claimant's view of sample 07 shows no reason
      code (Q5). _(checked once by hand; repeatable test in 045)_
- [ ] **AC-19:** A claim submitted while the adjudicator is stopped is decided after it starts again, and is reported as
      stuck if that takes more than 15 minutes. _(045)_

### When something goes wrong

- [ ] **AC-20:** If the claims database is down, claims-worker waits and continues by itself afterwards. No outcome is lost.
      _(045)_
- [x] **AC-21:** Logs contain claim ID, event ID, trace ID and outcome; never amounts, provider names, the fixed text, the
      claimant's ID or the AI report. _(unit)_

## Non-Functional Requirements

- 95% of claims show their outcome within 60 seconds of submitting when all services run (NFR-2; measured in 041).
- claims-worker keeps using at most 3 database connections (LLD 4.4).
- The stuck-claim check reads one index-backed query; it adds no noticeable load with 10,000 claims.
- All fast tests of this repository together stay under 10 seconds.

## Out of Scope

- Human review: the staff list, the review page, `claim.reviewed.v1` and the feedback on the AI (023).
- Email or other notifications to claimants (backlog).
- Alerts on `claim_stuck` in Google Cloud (043); here the warning is only logged.
- Fixing a stuck claim automatically. A person looks and replays events (044).
- Withdrawing or appealing a claim (backlog).

## Open Questions

- **Q1** (resolved 2026-12-21: as proposed) How is `SUSPICIOUS_CONTENT` hidden from the claimant: an empty list of reason codes, or a
  stand-in code? _Answer:_ an empty list. The claims API contract already allows it; its description gets one sentence
  saying that the claimant's view may leave a code out. That is a backward-compatible contract change, made first as its
  own change.
- **Q2** (resolved 2026-12-21: as proposed) What happens to an outcome for an unknown claim or one still in `DRAFT`? _Answer:_ set it
  aside as dead and warn. It cannot happen without a fault, and a dead event can be replayed after the fault is fixed.
- **Q3** (resolved 2026-12-21: as proposed) How does the page learn about the outcome? _Answer:_ it asks the API again every 5
  seconds for at most 2 minutes, only on the page of a `SUBMITTED` claim. Pushing updates to the browser needs a new kind
  of connection and is not worth it for one wait per claim.
- **Q4** (resolved 2026-12-21: as proposed) Is a stuck claim reported once, or at every check while it stays stuck? _Answer:_ at every
  check, so that a lost warning or a restart of claims-worker cannot hide it. With 5 minutes between checks that is 12
  lines an hour per stuck claim.
- **Q5** (resolved 2026-12-21: as proposed) The roadmap gives 022 the end-to-end test of all samples, but the project's rule keeps
  tests over 10 seconds out of features until 045. _Answer:_ check all samples once by hand in this feature (AC-18), as
  in 021, and add the repeatable test to the 045 list. The roadmap line for 022 is changed to say so.

## Changelog

- 2026-12-21 — Created.
- 2026-12-21 — Q1 to Q5 resolved as proposed (D-026). Approved.
- 2026-12-21 — Plan approved, tasks written. In Progress.
- 2026-12-21 — Implemented. AC-4 (all or nothing in real PostgreSQL), AC-13 (keyboard), AC-18, AC-19 and AC-20 stay open
  until 045. AC-18 and AC-19 worked once by hand in Docker (T040): all samples as expected within about 1 s, sample 07
  shown with no code, a claim left waiting reported and decided after the adjudicator came back. `Database.save` ran
  against PostgreSQL for about 450 outcomes without a failed event.
