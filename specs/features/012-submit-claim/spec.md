# 012 — Submit a Claim

**Status:** In Progress <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 1 · **Created:** 2026-12-20 · **Owner:** Claims

## Summary

The claimant has saved a draft and sent the documents. Submitting checks that the files are really there and are what they
claim to be, and then hands the claim over for adjudication. From here on the claim must never get lost: the new status and
the event `claim.submitted.v1` are saved together, and a new background program, claims-worker, sends the event to Kafka.
If Kafka is down, submitting still works and the event follows later.

## User Stories

- **US-1:** As a claimant, I want to submit my claim and know at once that it was received.
- **US-2:** As a claimant, I want to be told which document is missing or wrong, before anybody works on my claim.
- **US-3:** As a claimant, I want a double click or a lost connection not to submit my claim twice.
- **US-4:** As the adjudication team, I want exactly one event per submitted claim, pointing to the exact files that were
  checked.
- **US-5:** As the operator, I want an outage of Kafka to delay claims but never to lose one.

## Acceptance Criteria

### Submitting

- [ ] **AC-1:** Given a draft whose files have all arrived, when the owner submits it, then the answer is 202 with status
      `SUBMITTED`, a `submitted_at` time and a second history entry. Reading the claim shows the same. _(integration)_
- [ ] **AC-2:** Given the same claim submitted 10 times at once, and once more later, then every answer is 202 with the same
      claim, and there is one history entry for it and one event. _(integration)_
- [ ] **AC-3:** A claim that already has an outcome (`NEEDS_REVIEW`, `APPROVED`, `REJECTED`) answers 202 with its current
      state. Nothing changes and no event is made. _(integration)_
- [ ] **AC-4:** Another claimant, an adjudicator or the admin submitting somebody else's draft gets the same 404 as for an ID
      that does not exist. Without a valid token: 401. _(integration)_

### Checking the files

- [ ] **AC-5:** Given 1 of 3 files has not arrived, then the answer is 409 `DOCUMENTS_MISSING` and names that document. After
      it is sent, submitting the same claim succeeds. _(integration)_
- [ ] **AC-6:** A file is refused with 422 `DOCUMENT_CONTENT_MISMATCH`, naming each wrong document, if its size or type in
      storage differs from the declared one, or if its first bytes are not those of a PDF, PNG or JPEG as declared. Tested
      for each type against each other type, plain text and a file shorter than the bytes looked at. _(unit, integration)_
- [ ] **AC-7:** After 409 or 422 the claim is still a draft, with unchanged history and no event. _(integration)_
- [ ] **AC-8:** The exact version of each file that was checked is saved and is the one named in the event. _(integration)_
- [ ] **AC-9:** At most 16 bytes of each file are read, also for a file of 5 MiB. _(integration)_

### The event

- [ ] **AC-10:** Status, file versions, history and event are saved together or not at all, also if the program stops in
      between. _(integration)_
- [ ] **AC-11:** The event fits `claim.submitted.v1.schema.json`, has the claim ID as its key, and contains neither the
      description, the file names nor an email address. _(integration)_
- [ ] **AC-12:** The event carries the trace ID of the submit request. _(e2e)_
- [ ] **AC-13:** With everything running, the event is in Kafka at most 5 seconds after the 202. _(e2e)_

### When something fails

- [ ] **AC-14:** Given Kafka is stopped, when 3 claims are submitted, then each answer is 202 within 1 second. After Kafka
      returns, all 3 events arrive within 60 seconds without a restart of our services. _(e2e)_
- [ ] **AC-15:** Given claims-worker is stopped, then claims can be submitted; after it starts, their events arrive. _(e2e)_
- [ ] **AC-16:** Given storage does not answer, then submitting gives 503 `STORAGE_UNAVAILABLE` within 5 seconds, the claim
      stays a draft, and a later attempt succeeds. No database connection is held meanwhile. _(integration)_

### Running it

- [ ] **AC-17:** `docker compose up --build --wait` also starts claims-worker, from the same image as the API, and reports it
      healthy only when it is running. On a stop signal it ends by itself within 10 seconds. _(e2e)_
- [ ] **AC-18:** No log line or error answer contains a file name, provider name, description or upload address. One claim ID
      finds the lines of the submit request. _(integration)_
- [ ] **AC-19:** The contract declares new answers before the code uses them, as its own change. _(integration)_

## Non-Functional Requirements

- Submitting a claim with 3 documents takes less than 200 ms at p95 locally, one request at a time.
- The API needs no connection to Kafka and no Kafka setting.
- claims-worker uses at most 3 database connections (LLD 4.4).
- Image under 300 MB.

## Out of Scope

- Deciding the claim (021) and saving the outcome (022). Until then claims stay `SUBMITTED`.
- A check for claims that wait too long for an outcome (022).
- Looking deeper into a file than its first bytes. A damaged, encrypted or unrelated document passes here; later the AI or
  a person notices it.
- Replacing a wrong file (D-019). After `DOCUMENT_CONTENT_MISMATCH` the claimant starts a new claim, and the answer says so.
- Withdrawing or changing a submitted claim (backlog, see Q1).
- Detecting two claims for the same invoice (backlog).

## Open Questions

None. Answered by the user on 2026-12-20:

- **Q1** Whether a claimant may withdraw or change a submitted claim is decided later; it is in the backlog of the roadmap.
  In this feature submitting is final.

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Q1 moved to the backlog.
- 2026-12-20 — Approved.
