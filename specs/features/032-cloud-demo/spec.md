# 032 — Google Cloud Demo

**Status:** In Progress <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 3 · **Created:** 2026-12-23 · **Owner:** Platform

> On 2026-12-23 the user asked for this feature, its two steps and the start of Kafka on the same day, before a demo. The text below was
> written while the platform was starting; the user has not reviewed the wording yet.

## Summary

The only open feature of Phase 3. It replaces the four rows 030, 031, 033 and 034 and takes over what was still open in them. The complete platform,
with data-uploader, BigQuery, the admin page and real Gemini, runs on Google Cloud for the first time. **Step 1** creates it with Terraform and checks
one service after the other. **Step 2** deploys all services in one go with the GitHub pipeline. Then the website stays live for a
demo, and goes down the same evening.

## User Stories

- **US-1:** As the operator, I want to see each service work on its own, so that a fault is found at the service that causes it.
- **US-2:** As the operator, I want one button that deploys the whole application, so that I do not start one run per service.
- **US-3:** As an admin, I want to create users on the public website, so that other people can try the platform.
- **US-4:** As the operator, I want everything that costs money gone in the evening, while the users stay.

## Acceptance Criteria

Step 1, service by service

- [x] **AC-1:** Given the base of 2026-12-22, when it is applied again, then it only adds things. _(manual)_
- [x] **AC-2:** When `up` ends, then Kafka has the seven topics, and both migration jobs have succeeded. _(manual)_
- [x] **AC-3:** web, claims-api and ai-pre-adjudication answer as intended: the first two for everybody, the last refuses a caller without
      the right. _(manual)_
- [x] **AC-4:** claims-worker, adjudicator and data-uploader report in their logs that they run; the virtual machine has no public address. _(manual)_
- [x] **AC-5:** The passwords of the five cloud users from the time before `up` still work (033 AC-13). _(manual)_
- [x] **AC-6:** An admin creates a user on Google Cloud, who signs in with the first password and has the chosen role. _(manual)_
- [ ] **AC-7:** Samples 01 to 07 are read by real Gemini and get their expected outcome; 08 is refused at submit. _(manual)_
- [x] **AC-8:** The results of the AI are in BigQuery, one row for each claim it read. _(manual)_

Step 2, all at once

- [x] **AC-9:** The button `release` offers `all`: it checks every service, then deploys all. If one check fails, nothing is deployed. If one
      deployment fails, the others still finish. _(unit)_
- [x] **AC-10:** After one run with `all`, every Cloud Run part runs the newest commit of `main`, and a new claim is still decided. _(manual)_

Live, and down

- [ ] **AC-11:** A claimant submits a claim on the public website, and staff and admin see their pages. _(manual)_
- [ ] **AC-12:** After `down`, `status` says that nothing is running. The users and the BigQuery results are still there. _(manual)_
- [ ] **AC-13:** The cost shown by Billing is recorded. _(manual, a day later)_

## Non-Functional Requirements

- Cost: about $0.32 per hour while up. Down on the same day (D-041).
- Security: no service account key, no password on the screen or in a log.

## Out of Scope

- Keeping claims after `down`. Claims, documents and the history of access changes are deleted (D-041); users and AI results stay.
- Replacing the running virtual machine from GitHub: that stays with `up` (D-049).
- Load, outages and faults made on purpose (041, 045).

## Changelog

- 2026-12-23 — Created. Merges 034 and the open tasks of 030, 031 and 033 (D-055).
