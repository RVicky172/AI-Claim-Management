# 021 — Adjudicator

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 2 · **Created:** 2026-12-20 · **Owner:** Adjudication

## Summary

The background service that decides claims. It receives each submitted claim from Kafka, asks the AI agent (020) what the
documents say, and applies nine fixed rules in order. The result is **approved**, **rejected** or **needs review**, with a
reason. The outcome, the facts behind it and the event `claim.adjudicated.v1` are saved together. A claim gets exactly one
outcome, even if its event arrives twice or the service crashes halfway. If the AI fails or is unsure, a person decides.

## User Stories

- **US-1:** As a claimant, I want a clear claim to be decided within a minute, without waiting for a person.
- **US-2:** As a claimant, I want a short, plain reason for the outcome.
- **US-3:** As a person reviewing claims, I want every doubtful claim to come to me, with what the AI reported.
- **US-4:** As the operator, I want to explain any old decision: which facts, which model, which prompt, which rule.
- **US-5:** As the operator, I want repeated events and crashes to cause neither a second outcome nor needless AI cost.
- **US-6:** As the claims team, I want one event per decided claim in the agreed form, to show the outcome (022).

## Acceptance Criteria

_(unit)_ = small test with a pretended AI agent and a pretended database, part of the 10-second gate. _(045)_ = needs real
Kafka or PostgreSQL, so it waits for the full test round and stays unticked until then.

### Rules

The rules are checked in this order, and the first match decides. Each outcome has exactly one reason code.

| # | Condition | Outcome | Reason code |
| --- | --- | --- | --- |
| 1 | Service date more than 180 days before submission | REJECTED | `SERVICE_DATE_TOO_OLD` |
| 2 | No usable answer from the AI agent | NEEDS_REVIEW | `ASSESSMENT_UNAVAILABLE` |
| 3 | Suspicious content reported | NEEDS_REVIEW | `SUSPICIOUS_CONTENT` |
| 4 | No valid invoice, or no invoice total | NEEDS_REVIEW | `NO_VALID_INVOICE` |
| 5 | Confidence below 0.80 | NEEDS_REVIEW | `LOW_CONFIDENCE` |
| 6 | Provider, service date or currency missing or different from the claim, or line items do not add up to the total | NEEDS_REVIEW | `DETAILS_MISMATCH` |
| 7 | Claimed amount above the invoice total | REJECTED | `AMOUNT_EXCEEDS_INVOICE` |
| 8 | Claimed amount above $1,000.00 | NEEDS_REVIEW | `ABOVE_AUTO_APPROVAL_LIMIT` |
| 9 | None of the above | APPROVED | `ALL_CHECKS_PASSED` |

- [x] **AC-1:** Each of the nine rules gives the outcome and reason code in the table. When several conditions are true, the
      lowest number wins. _(unit)_
- [x] **AC-2:** Both sides of every limit are right: 180 days passes and 181 is rejected; confidence 0.80 passes and 0.79 does
      not; $1,000.00 is approved and $1,000.01 is not; a claim equal to the invoice total passes and one cent more is
      rejected. Days are counted from the service date to the UTC date of submission. _(unit)_
- [x] **AC-3:** An approval is for the claimed amount, also when the invoice total is higher. For every other outcome the
      approved amount is 0. _(unit)_
- [x] **AC-4:** Provider names count as equal if they differ only in upper and lower case, punctuation or spaces. Any other
      difference is a mismatch (Q2). _(unit)_
- [x] **AC-5:** An invoice without line items is a mismatch, because its total cannot be checked. _(unit)_
- [x] **AC-6:** For samples 01 to 07, with the facts that the fake reader reports, the outcome and reason code are those in the
      sample's `claim.json`. _(unit)_
- [x] **AC-7:** The limits 180 days, 0.80 and $1,000.00 are settings with these values as defaults. An invalid value stops the
      service at start, with a message naming the setting. _(unit)_

### Asking the AI agent

- [x] **AC-8:** A claim rejected by rule 1 never reaches the AI agent. _(unit)_
- [x] **AC-9:** The agent receives only claim ID, claim type and documents with their exact versions; never the claimed amount,
      date or provider. _(unit)_
- [x] **AC-10:** After 429, any 5xx, a lost connection or no answer within 45 seconds, the agent is asked again: at most 3
      attempts, with waits of about 2 and 8 seconds. After the third failure rule 2 applies. _(unit, with a pretended clock)_
- [x] **AC-11:** After 422, or a 200 that does not fit `ai-agent.v1.yaml`, there is no second attempt and rule 2 applies.
      Nothing is guessed or repaired. _(unit)_
- [x] **AC-12:** After 401, 403 or 404 the service waits and repeats the same claim, and logs a warning, because our own
      setup is wrong and every claim would fail (Q1). No outcome is saved. _(unit)_
- [ ] **AC-13:** On Google Cloud each request carries a Google-signed token for the AI agent; locally none is needed. Which one
      applies is a setting. _(unit; first real use in 032)_

### One outcome per claim

- [ ] **AC-14:** Outcome, reason code, approved amount, facts, model, prompt version and the event are saved together or not at
      all. _(unit for the order of steps; 045 with PostgreSQL)_
- [ ] **AC-15:** The same event again, or another event for a decided claim, changes nothing, sends no second event and does not
      ask the AI agent. _(unit; 045)_
- [ ] **AC-16:** Facts are saved as soon as they arrive. If the service stops before the outcome is saved, the repeated event
      uses the saved facts and does not ask the AI agent again. _(unit; 045)_
- [ ] **AC-17:** Two instances handling the same claim at once produce one outcome and one event. _(045)_
- [x] **AC-18:** The saved facts are exactly what the agent reported, and are never changed afterwards. _(unit)_

### The event

- [x] **AC-19:** The event fits `claim.adjudicated.v1.schema.json` for every reason code, has the claim ID as its key, and
      carries the facts, or null if there are none. _(unit)_
- [x] **AC-20:** The text for the claimant is a fixed sentence for each reason code. It contains no word from the documents or
      the AI, and the text for `SUSPICIOUS_CONTENT` does not mention the suspicion (Q3). _(unit)_
- [x] **AC-21:** The trace ID of the submit request is passed to the AI agent and to the new event. _(unit)_

### When something goes wrong

- [x] **AC-22:** An event that does not fit `claim.submitted.v1.schema.json` is set aside as dead, and the next claim is
      handled. Unknown extra fields are ignored. _(unit)_
- [ ] **AC-23:** If the database is down, the service waits and continues by itself afterwards. No claim is skipped or lost.
      _(045)_
- [ ] **AC-24:** An unexpected error for one claim sets that claim aside for a later retry; others go on. _(045)_

### Running it

- [ ] **AC-25:** `docker compose up --build --wait` prepares the adjudication database and starts the service without a Google
      account. It is reported healthy only while it is running. _(checked once by hand; repeatable test in 045)_
- [ ] **AC-26:** On a stop signal the service ends by itself within 10 seconds. A claim in progress is handled again after the
      next start. _(045)_
- [x] **AC-27:** Logs contain claim ID, event ID, trace ID, outcome, reason code and duration; never provider names, amounts,
      document addresses, the claimant's ID or the AI's notes. _(unit)_

## Non-Functional Requirements

- 95% of claims are decided within 60 seconds of submitting when all services run (NFR-2; measured in 041).
- One claim takes at most about 3 minutes, even if every attempt to reach the AI agent times out.
- Each instance handles one claim at a time and uses at most 2 database connections (LLD 4.4).
- All fast tests of this repository together stay under 10 seconds.
- Image under 300 MB.

## Out of Scope

- Saving the outcome in the claim and showing it. Until 022 claims stay `SUBMITTED` on the website.
- The end-to-end test of all samples, and the check for stuck claims (022).
- Human review, `claim.reviewed.v1` and storing the feedback on the AI (023).
- Creating the service, its identity and its permissions on Google Cloud (030, 031).
- Deciding a claim again after the rules or the model changed. An outcome is final; only a person can change it (023).
- Detecting two claims for the same invoice (backlog).

## Open Questions

None. Answered by the user on 2026-12-20, all as proposed:

- **Q1** If the AI agent refuses the adjudicator itself (401, 403 or 404), the service waits and repeats until the setup is
  fixed. Claims are delayed, not sent to a person (AC-12).
- **Q2** Provider names must match strictly, apart from upper and lower case, punctuation and spaces (AC-4). Feedback from 023
  will show whether this is too strict.
- **Q3** For a suspicious document the claimant reads only "A person will check your claim." Other reasons are named plainly
  (AC-20). Feature 022 must not show the code `SUSPICIOUS_CONTENT` to claimants.

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved; Q1 to Q3 answered.
- 2026-12-21 — Implemented. AC-13 stays open until 032 (first real Google token); AC-14 to AC-17 and AC-23 to AC-26 until
  045. AC-14 to AC-16 and AC-25 worked once by hand in Docker (T040).
