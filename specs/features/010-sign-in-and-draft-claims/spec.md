# 010 — Sign-in and Draft Claims

**Status:** Draft <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 1 · **Created:** 2026-12-20 · **Owner:** Claims

## Summary

The first real claim feature. claims-api learns who is calling, what they may do, and how to save a claim as a draft in
its own database. A draft can be read again by its owner and by nobody else. Uploading files, submitting and the website
follow in 011 to 014 and build on this.

## User Stories

- **US-1:** As a claimant, I want to enter my claim and have it saved, so that I can add documents next.
- **US-2:** As a claimant, I want nobody else to see my claim, or even to learn that it exists.
- **US-3:** As a claimant, I want a double click or a lost connection not to create two claims.
- **US-4:** As a service developer, I want one place that decides who may do what, so that a new endpoint cannot
  forget it.

## Acceptance Criteria

### Who is calling

- [ ] **AC-1:** Given no token, a damaged, expired or foreign-project token, when any `/v1` endpoint is called, then the
      answer is 401 as a problem document, without saying which check failed. _(integration)_
- [ ] **AC-2:** Given the token of each of the five test users, when they create a claim, then it is saved under the user
      ID from the token. An ID sent by the client is never used. _(e2e)_
- [ ] **AC-3:** A missing or unknown role counts as claimant; an adjudicator without claim types has no groups.
      _(unit)_
- [ ] **AC-4:** `/health/live` and `/health/ready` need no token. Ready returns 503 within 3 seconds while the database is
      down, and 200 again after it returns, without a restart. _(integration)_

### What they may do

- [ ] **AC-5:** One table maps roles to permissions as in `docs/07-users-and-access.md` 7.2. Each cell has a test for
      allowed or refused, also for permissions whose endpoints come later. _(unit)_
- [ ] **AC-6:** An endpoint that declares neither a permission nor that it is public makes the gate fail. _(unit)_
- [ ] **AC-7:** Given a draft of `claimant@`, when `claimant2@`, an adjudicator or the admin reads it, then the answer is
      404, identical to the one for an ID that does not exist. Drafts are private to their owner. _(integration)_

### Saving a draft

- [ ] **AC-8:** Given valid fields and 1 to 3 document descriptions, when the claim is created, then the answer is 201 with
      a `Location`, status `DRAFT`, and a history with one entry. Reading that address returns the same claim.
      _(integration)_
- [ ] **AC-9:** These are refused with 422 and a list naming each wrong field, and nothing is saved: an unknown claim type;
      a provider name of 1 or 121 characters, or only spaces; an amount of 0, 10,000,001, or 10.5 cents; a service date
      in the future; 0 or 4 documents; a file of 5 MiB + 1 byte; files of 10 MiB + 1 byte together; another file type;
      an unknown field. The values just inside each limit are accepted. _(unit)_
- [ ] **AC-10:** A service date counts as future only if that day has not begun anywhere on Earth, so that nobody is
      refused because of their time zone. _(unit)_
- [ ] **AC-11:** Given the same `Idempotency-Key` and body sent twice, or 10 times at once, then one claim exists and
      every answer is 201 with the same claim. With another body: 409. The same key from another user is independent. A
      missing key: 422. _(integration)_
- [ ] **AC-12:** Creating writes claim, documents and history together or not at all. The history says who and when.
      _(integration)_

### Running it

- [ ] **AC-13:** After `docker compose up --build --wait` on an empty or an existing database, all tables of this service
      exist, including those of eventkit. Migrations can go one step back and forward again. _(integration, e2e)_
- [ ] **AC-14:** A page from `http://localhost:5173` may call the API; a page from another address may not. _(integration)_
- [ ] **AC-15:** Every error, also an unexpected one, has the form of RFC 9457 with a stable `code` and the trace ID. It
      never contains internal details. _(integration)_
- [ ] **AC-16:** Each request writes one log line with method, route, status, duration, trace ID and, if there is one, the
      claim ID. No log contains a token, email address, provider name, description or file name. _(integration)_

## Non-Functional Requirements

- Creating and reading a draft take less than 100 ms at p95 locally, one request at a time.
- At most 4 database connections per instance (LLD 4.4).
- Verifying a token never blocks the event loop for more than 100 ms.
- The answers match `claims-api.v1.yaml`, checked by a test against real answers.
- Image under 300 MB.

## Out of Scope

- Upload URLs and the renewal endpoint (011). Submitting (012). Listing and downloading (013). The website (014).
- Endpoints for adjudicators (023) and admins (044). Their permissions are defined here.
- Changing or deleting a draft. Drafts never submitted are deleted after 30 days in Phase 3.
- Registration and forgotten passwords: these are Firebase features, see Q1.

## Open Questions

- **Q1** [NEEDS CLARIFICATION] Who may get an account on Google Cloud? If anyone can register, strangers could use the
  public demo and its credit. _Proposed:_ registration is switched off. You create the accounts, as the test users are
  created locally. The website then has sign-in, but no "create account".
- **Q2** [NEEDS CLARIFICATION] The contract says that creating a claim also returns upload addresses. Those belong to
  011. _Proposed:_ until then `uploads` is an empty list, which the contract allows. Reading **one** claim moves from 013 to
  here, because privacy cannot be tested without it.

## Changelog

- 2026-12-20 — Created.
