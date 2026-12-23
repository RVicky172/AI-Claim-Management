# Claims Reimbursement Platform — Roadmap

> Each phase is a set of feature specs. Update statuses as work moves.
> Status legend: ⬜ Not started · 📝 Spec drafted · ✅ Spec approved · 🚧 In progress · ✔️ Done

**Last updated:** 2026-12-23

---

## Phase 0 — Foundation

_Goal:_ every team has a place to work and one command that checks its work.

| # | Feature | Owner | Spec | Status |
| --- | --- | --- | --- | --- |
| 000 | Monorepo foundation: folders, service skeletons, `check.py` | Platform | [spec](features/000-monorepo-foundation/spec.md) | ✔️ |
| 001 | Local platform: Kafka, PostgreSQL, storage and sign-in emulators, test users; `eventkit` with replay | Platform | [spec](features/001-local-platform/spec.md) | ✔️ |
| 002 | Continuous integration, one workflow per service | Platform | [spec](features/002-continuous-integration/spec.md) | ✔️ |
| 003 | Separate system, local and Google Cloud documentation; align service docs and numbering | Platform | [spec](features/003-local-gcp-documentation/spec.md) | ✔️ |
| 004 | Documentation source of truth and ownership map | Platform | [spec](features/004-documentation-source-of-truth/spec.md) | ✔️ |
| 005 | Four systems (Claims, Integration, AI pre-adjudication, Adjudication) in docs and diagrams; rename the AI service to AI pre-adjudication | Platform | [spec](features/005-four-systems-and-ai-pre-adjudication/spec.md) | ✔️ |

**Exit criteria:** on a clean clone, `python scripts/check.py` and `docker compose up` succeed, and an example event
passes through local Kafka.

## Phase 1 — Submit a claim

_Goal:_ a signed-in user submits a claim with documents, and an event appears in Kafka.

| # | Feature | Owner | Spec | Status |
| --- | --- | --- | --- | --- |
| 010 | Sign-in and draft claims | Claims | [spec](features/010-sign-in-and-draft-claims/spec.md) | ✔️ |
| 011 | Direct document upload with signed URLs | Claims | [spec](features/011-direct-document-upload/spec.md) | ✔️ |
| 012 | Submit: file checks, outbox, `claim.submitted.v1` | Claims | [spec](features/012-submit-claim/spec.md) | ✔️ |
| 013 | List own claims, download documents | Claims | [spec](features/013-list-claims-and-download/spec.md) | ✔️ |
| 014 | Web app: sign in, form, upload, claim list | Web | [spec](features/014-web-app/spec.md) | ✔️ |
| 015 | UI refresh with shadcn/ui and Tailwind | Web | [spec](features/015-ui-refresh/spec.md) | ✔️ |

**Exit criteria:** FR-1 to FR-6 pass locally. Stopping Kafka during submit loses nothing.

## Phase 2 — Adjudication

_Goal:_ every sample claim gets its expected outcome locally.

| # | Feature | Owner | Spec | Status |
| --- | --- | --- | --- | --- |
| 020 | AI pre-adjudication service with fake and Gemini providers | AI | [spec](features/020-ai-agent/spec.md) | ✔️ |
| 021 | Adjudicator: consumer, rules, `claim.adjudicated.v1` | Adjudication | [spec](features/021-adjudicator/spec.md) | ✔️ |
| 022 | Outcome saved and shown, without the code `SUSPICIOUS_CONTENT` for claimants (021); stuck-claim check; all samples checked once by hand (repeatable test in 045) | Claims, Web | [spec](features/022-outcome-saved-and-shown/spec.md) | ✔️ |
| 023 | Human review: AI result, decision, feedback; test through all three roles | Claims, Adjudication, Web | [spec](features/023-human-review/spec.md) | ✔️ |

**Exit criteria:** all eight scenarios in `tests/samples/` give the expected result with `--e2e`, and the path through
all roles in `docs/shared/03-users-and-access.md` 7.7 passes.

020 and 021 can run in parallel with Phase 1, because the contracts already exist.

## Phase 2.5 — AI pre-adjudication as its own integration

_Goal:_ the AI work runs apart from the main platform, started by an event, and its results stay available. **Has priority over the
open parts of Phase 3** (user, 2026-12-22). Everything is built and tried locally; Google Cloud follows in 032.

| # | Feature | Owner | Spec | Status |
| --- | --- | --- | --- | --- |
| 024 | Event-driven AI pre-adjudication: service `data-uploader` with its own consumer group and document copies, LangGraph agent, results in BigQuery, facts returned as an event; Terraform code for the virtual machine | AI, Adjudication, Platform | [spec](features/024-event-driven-pre-adjudication/spec.md) | ✔️ |
| 044 | Admin page: users, roles, failed events and replay | Claims, Web | [spec](features/044-admin-page/spec.md) | ✔️ |

**Exit criteria:** all eight samples end as expected in Docker while the adjudicator never calls the AI; every result can be read
from the BigQuery stand-in; an admin can change a role and replay a failed event on a page. **Met on 2026-12-22**, tried by hand in Docker.

044 comes after 024 and was moved here from a later phase; it keeps its number.

## Phase 3 — Google Cloud

_Goal:_ the same flow runs on Google Cloud and can be shown. One feature with two steps (user, 2026-12-23, D-055).

| # | Feature | Owner | Spec | Status |
| --- | --- | --- | --- | --- |
| 032 | Google Cloud demo. **Step 1:** create everything with Terraform and check one service after the other, data-uploader, BigQuery, the admin page and real Gemini included. **Step 2:** deploy all services in one go with the GitHub pipeline, and stay up until the demo of 035 | All | [spec](features/032-cloud-demo/spec.md) | 🚧 |

032 replaces the rows 030, 031, 033 and 034. What they built is in use, and their open tasks are now in 032:
[030 infrastructure](features/030-cloud-foundation/spec.md), [031 deployment by GitHub](features/031-continuous-deployment/spec.md),
[033 test users](features/033-cloud-test-users/spec.md). 034 (AI pre-adjudication on Google Cloud) never had a spec.

**Exit criteria:** a claim submitted on the public URL is read by real Gemini through the virtual machine, and decided; its result is in
BigQuery.

## Phase 4 — Demo

_Goal:_ one document leads through a complete demo: all services up, shown, and all of them down (user, 2026-12-23, D-057).

| # | Feature | Owner | Spec | Status |
| --- | --- | --- | --- | --- |
| 035 | Demo day: the [demo guide](../docs/gcp/08-demo-guide.md), and one complete run by it: up, check, show in a browser, down | All | [spec](features/035-demo-day/spec.md) | 📝 |

**Exit criteria:** somebody who follows only the demo guide shows every outcome on the public website, and nothing is running afterwards.

## Backlog (unscheduled)

- Withdraw or change a claim after submitting. To decide: may a claimant do it at all, and until when (before the outcome,
  or also during a review)? It needs a new status, a new event, and a rule for claims being decided at that moment. Until
  then submitting is final (012).
- More roles: supervisor, auditor, amount limits per person
- Scale the adjudicator from consumer lag (Kafka autoscaler or CREMA)
- Duplicate-claim detection; email notifications
- Keep the platform running between demos, with its own budget (D-041)
- Database sign-in with IAM in place of passwords; internal-only ingress for AI pre-adjudication
- Taken off the plan on 2026-12-23 (user), numbers kept: 041 load and failure tests against NFR-1 to NFR-5; 042 audit service as another consumer group;
  043 dashboard and alerts; 045 full round of the slow tests below

### Slow tests not run yet (045)

Collected while building. Add a line for every slow test a feature leaves out.

- Run the existing integration and end-to-end tests again, for all services.
- 002: decide whether GitHub runs the integration tests, and when.
- 014: sample 01 through a real browser; keyboard only; 360 pixels wide; closing the tab signs out.
- 020: the service in Docker reads a sample from the local storage.
- 021: the three transactions against real PostgreSQL (repeated event, stop after the facts are saved); two instances on
  one claim give one outcome and one event (AC-17); database down, then back (AC-23); an unexpected error sets one claim
  aside (AC-24); a stop during a claim ends within 10 s and the claim is decided after the restart (AC-26); samples 01 to
  07 through Docker, as tried once by hand in T040 (AC-25).
- 022: end-to-end test of all eight samples through the running system, submit to outcome on the page (AC-18); a claim
  submitted while the adjudicator is stopped (AC-19); claims database down, then back (AC-20); outcome, history and AI
  report saved together and a repeated event against real PostgreSQL (AC-4, AC-5); the stuck-claim query against real
  PostgreSQL, over 100 claims (AC-14, AC-15); keyboard use of the new page parts (AC-13).
- 015: the new look clicked through in a real browser with keyboard only (headless screenshots at 1440 and 390 px were
  checked by eye on 2026-12-21).
- 023: two decisions on one claim at the same moment, and decision, review, history and event saved all or nothing,
  against real PostgreSQL (AC-14, AC-16); the accuracy counts of LLD 4.12 over a known set of reviews (AC-23); the path
  through all roles in docs/07 7.7 as a repeatable end-to-end test, also through the staff pages in a browser (AC-24;
  walked once through the API in T050, the browser part not yet); Kafka down while a person decides, and the adjudication
  database down for the feedback consumer (AC-25); keyboard only and 360 pixels wide on the staff list, review page and
  decision form.
- 030: up stopped on purpose at several points, then repeated, and then down (AC-4, AC-5, AC-14); passwords differ from those of the
  up before (AC-9; can be seen at the first up of 031).
- 024: joining claim and report against real PostgreSQL, both events at the same moment included, with one outcome and one event (AC-13);
  the export to the BigQuery stand-in, repeated rows included, as a repeatable test (AC-18 to AC-20); two data-uploaders on one claim give one report;
  storage, agent, BigQuery and data-uploader's own database down, then back; a stop during a run; the changed end-to-end tests, also that staff
  cannot create claims (D-050), and the staff and claimant pages in a real browser (AC-26); the start script of the virtual machine on an imitation
  of the machine, as tried once by hand in T061.
- 044: the SQL of users and failed events against real PostgreSQL; two admins at the same moment and a service that stops between the steps of a change, as
  repeatable tests; the integration fixture of claims-api (repaired: it did not empty `claim_reviews`) and the end-to-end tests with seven topics, both changed and not run; replay in each service while it
  is stopped; the admin pages in a real browser with keyboard only and 375 pixels wide (done once by hand).
- Every later feature: outages; speed; faults made on purpose.
