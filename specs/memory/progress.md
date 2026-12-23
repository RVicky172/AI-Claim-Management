# Progress Log

Newest first. One entry per working session.

```
## YYYY-MM-DD — <feature id or "chore">
**Done:** …
**Next:** …
**Blockers:** …
```

---

## 2026-12-23 — 035-demo-day (T030, T031)

**Done:** The demo took place. Afterwards the platform was taken down on the user's request: 43 parts in 11 min 43 s, no errors. Nothing runs; 5 users and 2 BigQuery results are still there (AC-3).
032 T090: outdated wording corrected in 25 documents and two figures.
030, 031 and 033 closed. On the way: `status.py` hung when `gcloud` did not answer; repaired, test first.
**Next:** 032 T041: the cost in Billing, a day later (the trial images are deleted); T091 and T092 of 032; the user's review of the deployment guide (031 AC-21). The next up proves AC-1 (ask).
**Blockers:** Google refuses Gemini with 403 for this billing account.

## 2026-12-23 — 032-cloud-demo (T001 to T030, T080)

**Done:** Phase 3 merged into one feature (D-055). The complete platform runs on Google Cloud, data-uploader's machine, BigQuery and the admin page for the first time. An
admin created a user there. All services deployed in one go by GitHub in 3 min 9 s. New document with one figure per Google Cloud service, and a demo guide (035, draft). For the demo the fake reader is live. Real Gemini refused our
form (`maxItems`); repaired as v2, tested first.
Bug fix: `infra/status.py` showed the virtual machine as `?`, because a real machine has a field `metadata` of its own; the test now has one too.
On the user's request all claim data on Google Cloud was deleted for a fresh demo (three databases, both buckets, BigQuery: 32 claims). Users, access history and services stay.
035 T010 closed: the user clicked through the public website and reported that everything worked. The logs show two submitted claims and no new user, and the user
decided to skip the remaining samples and creating a user; AC-2 stays open until the demo. Counted afterwards: no claim data left on Google Cloud.
035 T011: demo guide compared with code, samples and the running platform, and corrected.
New document `docs/shared/06-networking.md` with figures 42 to 44: connections locally, on Google Cloud and of the CI/CD pipeline.
**Next:** the user's decision about the billing account for Gemini; then samples 01 to 07 again. Down in the evening, after asking.
**Blockers:** Google refuses Gemini with 403 for this billing account.

## 2026-12-22 — 044-admin-page (tasks, all of T001 to T092): Implemented

**Done:** Admins create users, change access and see every change; removed access stops at the next request. Failed events of all three services are on one page, with
replay and discard. *My claims* is for claimants only (D-054). All 34 criteria proven by fast tests or tried in Docker and headless Edge. Gate 7.3 s, all images build. Phase 2.5 is complete.
Not run: `--integration`, `--e2e` (045). Nothing was created on Google Cloud. 
**Next:** 034, which needs the user's go-ahead: first `base` with `claimsUserAdmin`, and try whether its three rights are enough.
**Blockers:** none

## 2026-12-22 — 044-admin-page (plan)

**Done:** Spec approved; creating users of every role added (Q2). Draft plan: failed events travel as two new events, changes of access are recorded before they are made.
**Next:** the user's answers to P1 to P3; then `/spec-tasks 044`, starting with the contracts and a spike on keeping local users over a restart.
**Blockers:** waits for the user.

## 2026-12-22 — 044-admin-page (spec)

**Done:** Draft spec with 29 criteria and seven open questions. The largest is Q1: failed events of all three services, or of claims-worker only.
**Next:** the user's review and answers; then `/spec-plan 044`.
**Blockers:** waits for the user.

## 2026-12-22 — 024-event-driven-pre-adjudication (T090 to T092): Implemented

**Done:** All 26 criteria proven, by fast tests or tried in Docker. Last tried: two independent consumer groups, a row sent twice counts once, a person rejects and changes an
outcome, a stopped agent leads to `NEEDS_REVIEW`. Slow tests listed under 045. All gates green, images build.
**Next:** 044 (admin page): spec first. Before a pull request is merged: add `data-uploader / check` to GitHub's rule for `main`, after the first push.
**Blockers:** none. No `up` on Google Cloud before 034.

## 2026-12-22 — 024-event-driven-pre-adjudication (T081)

**Done:** Twelve diagrams redrawn, one new (25, data-uploader). HLD, deployment guide and system pages describe the new flow; the notes about old diagrams are gone.
**Next:** T090 to T092.
**Blockers:** none

## 2026-12-22 — 024-event-driven-pre-adjudication (T060 to T062)

**Done:** Terraform for data-uploader, tested with mocks only, nothing created: identity, BigQuery dataset and tables in `base`; second bucket, subnet, fixed internal address, disk and
virtual machine in `demo`. The agent is called only by data-uploader and reads only the copies. `status.py` counts machines and disks. The start script ran on an
imitation of the machine, restart and power cut included (D-051). LLD, cost and guides updated; new parts are marked *not applied yet*. All fast checks green.
**Next:** T081 (diagrams, HLD text, deployment guide), T090 to T092. For 034: apply `base` before `demo`; try first whether the machine reaches Cloud Run, images and Kafka
without a public address, and whether its logs can be searched by `claim_id`.
**Blockers:** none. `up` stops by itself until GitHub has stored an image of data-uploader; still, do not run it before 034.

## 2026-12-22 — 024-event-driven-pre-adjudication (T001 to T051, T070, T080)

**Done:** The new flow runs locally: `data-uploader` hears each submitted claim, copies the documents, asks the LangGraph agent, answers with an event and fills
the BigQuery stand-in. The adjudicator joins both events and no longer calls the AI. All samples end as expected; nothing was lost while the worker was stopped.
Also, on the user's request: only claimants create claims, on the website and in the API (D-050). All fast checks green.
**Next:** T060 to T062 (Terraform with mocks, `status.py`), T081 (diagrams, GCP documents), T090 to T092.
**Blockers:** none. **Do not run `up` with this code before T061 and 034:** no data-uploader exists on Google Cloud, so claims would wait there forever.

## 2026-12-22 — 024-event-driven-pre-adjudication (spec, plan, tasks)

**Done:** New Phase 2.5 with priority: 024, then 044 (moved from Phase 4). New 034 in Phase 3 for the real run on Google Cloud. The user decided: the AI
result returns as an event and the rules decide; LangGraph now; local first; one review before the code (D-047, D-048). Spec, plan and
tasks written. No code, nothing created on Google Cloud.
**Next:** The user reviews 024, plan points P1 to P4 included. Then T001.
**Blockers:** the review

## 2026-12-22 — 033-cloud-test-users (T031, T090, T091)

**Done:** Up without Kafka. All five test users signed in on the public website, staff pages only for three of them; after `renew`, old
passwords and old sessions were refused. Down; `status` says that nothing is running. Learned: right after up, Google refuses some requests itself.
Deployment guide 5.10 and users document 7.5 describe the cloud users; approved by the user (T090).
All gates green, images build (T091).
**Next:** 033 T032 at the next up, then T092. From 2026-12-23: cost in Billing (030 T045, 031 T067), number of images, delete the trial images.
**Blockers:** none

## 2026-12-22 — 031-continuous-deployment (T064 to T067) and 033-cloud-test-users (T010 to T030)

**Done:** 031: complete platform up in 29 min 49 s and down in 11 min 44 s, all settings as designed. A push to the website was live after 115 s. A
failing migration, a worker that never connects and an API that does not start were stopped or put back without a failed request; rollback in 65.5 s. Two
faults in `deploy.py` found and corrected (`50b5aba`): a false alarm, and a rollback that could have chosen a faulty version.
033: spec, plan and tasks approved; `infra/cloud_users.py` written and run for real. The five test users exist (D-046).
**Next:** From 2026-12-23: cost in Billing (030 T045, 031 T067), number of images, delete the trial images. Then 031 T090 and 033 T031.
**Blockers:** none

## 2026-12-22 — 031-continuous-deployment (T001 to T063)

**Done:** LLD 4.9 (start checks, migration jobs), 4.10 (role `claimsDeployer`, sign-in condition), 4.14, 4.16 and 4.18 (new resources,
marked *target*; a test keeps the marks honest). Both spikes run on Google Cloud with temporary resources, all deleted: the small role is
enough; Cloud Run does not stop a faulty worker, so `deploy.py` must watch it and put the old version back (plan §6).
eventkit: `Ready` opens a port when the consumers have their place in Kafka and the database answers.
The adjudicator and claims-worker use it.
`infra/deploy.py` stores, deploys and rolls back one service; tested with an imitation of Cloud Run only.
Sign-in for GitHub, `sa-deployer` with its small role and the image clean-up are in `infra/terraform/base`, applied: 12 added, 1 changed; a second plan shows no changes.
Services, workers and migration jobs are in `infra/terraform/demo`; the workers are not applied yet.
Workflows: `deploy.yml`, called by the four services and by the button `release.yml`; the button has stored the first image of all four services.
The user stored the two GitHub secrets.
The first push failed while building, because Compose on GitHub is older; corrected.
Google refused a sign-in from another branch, and refused `sa-deployer` a secret.
Up without Kafka, all settings as designed, GitHub deployed claims-api, plan showed no changes, down. `deploy.py` corrected: moving `main` needed
a right that GitHub does not have.
**Next:** T064 to T067 with a go-ahead, on one day: complete up. T061 closes with the next push that changes a service.
**Blockers:** none

## 2026-12-22 — 030-cloud-foundation (T041 to T045)

**Done:** The user installed `gcloud`, created the project and moved it into their test organization (D-043). Setup guide 1.4
and 1.10 describe the organization, its policies and the checks. Billing, budget, APIs, Gemini and the Kafka limit checked.
State bucket created and base applied: 31 resources, nothing billed by the hour. Phone sign-in set to off in the code, because each run
reported a change.
Up without Kafka took 8 min 15 s, adding Kafka 28 min 56 s, down 7 min 37 s; all checks passed and `status` says that nothing is
running. Corrected: `kafka_bootstrap` had no port. New: `docs/gcp/05-kafka-guide.md` and
`06-terraform-guide.md`, for learning and setup.
Design documents, figure 24 and `specs/architecture.md` corrected to what was built (T090).
The user approved them. All gates green, images build (T091).
**Next:** The cost in Billing from 2026-12-23 (T045), then T092 closes 030. 031: spec and plan approved, tasks written (D-044, D-045); next T001.
**Blockers:** none

## 2026-12-22 — 030-cloud-foundation (T001 to T040)

**Done:** Spec, plan and tasks approved; changed on request from `gcloud` scripts to Terraform, with everything up and
everything down (D-041, D-042). `infra/terraform/base` and `demo` with 10 mocked tests, `infra/status.py`, repository tests,
a seventh GitHub workflow, HLD 3.10 and 3.11 and LLD 4.18 with figures 23 and 24. Gate 6.2 s. Nothing was created on Google
Cloud. Pushed as `1907cad`; all seven workflows passed, and the merge rule requires them.
**Next:** T041 by the user: account and project. Then the real run, T042 to T045.
**Blockers:** none

## 2026-12-22 — 002-continuous-integration

**Done:** Six GitHub workflows around one shared `check.yml`; `scripts/changed.py` decides what a change affects; 33 fast
tests guard the workflow files (D-040). All six passed on the first Linux run, the slowest (`web`) in 51 s. A rule on `main` requires
the six checks. Two trial pull requests proved it: one document change was mergeable after 10 s, a formatting mistake was
blocked; both closed, branches deleted. The project moved to a public repository, branch `main` (D-039). Integration and
end-to-end tests not run.
**Next:** Phase 3 (030, Google Cloud) after the user's go-ahead.
**Blockers:** none

## 2026-12-22 — chore: database viewer and service names (001)

**Done:** Added pgAdmin (`pgadmin`, http://localhost:8086; DbGate was tried first and replaced) and renamed the vague Compose services (D-038). Checked on the
running system: all services healthy, each database user refused by the other database, pgAdmin loads both
servers and their passwords work. `python scripts/check.py` run; end-to-end tests not run.
**Next:** 002 (continuous integration).
**Blockers:** none

## 2026-12-21 — 005-four-systems-and-ai-pre-adjudication (commit B: four systems and diagrams)

**Done:** Commit A (the rename) pushed as 89c62bb. `docs/system/` renamed to `docs/shared/`; the detailed design split
into one page per system in `docs/systems/` (Claims, Integration, AI pre-adjudication, Adjudication), each with the same
nine headings, plus a context page with every connection. Every service README names its system
(`tests/repo/test_systems.py`). Diagrams reviewed against the code: 03, 13, 14, 18, 21 and 01 corrected; new 00 (four
systems) and 22 (CI/CD). The user asked for no Mermaid (D-037): all ten Mermaid diagrams are now drawn by
`scripts/draw_diagrams.py` (new table, link and sequence helpers), the `.mmd` files and `--mermaid` are gone, and
`tests/repo/test_diagrams.py` refuses Mermaid. Drawing twice changes nothing. `python scripts/check.py`: 5.8 s;
`docker compose build`: green.
**Next:** commit B after the user's go-ahead, then 002 (continuous integration).
**Blockers:** None.

## 2026-12-21 — 005-four-systems-and-ai-pre-adjudication (commit A: the rename)

**Done:** Spec, plan and tasks approved (Q1 to Q6, P1 to P4 as proposed). T001 to T027: `ai-agent` is now
`ai-pre-adjudication` everywhere: service folder, package `ai_pre_adjudication`, compose service, contract
`ai-pre-adjudication.v1.yaml`, adjudicator settings `AI_PRE_ADJUDICATION_URL`/`_AUTH` (old names refused) and module
`pre_adjudication.py`, website text, docs, six diagrams, constitution 1.3.1. `tests/repo/test_names.py` keeps the old
name out (history and coding-assistant uses allowed; spec AC-9 changed). The contract structure is unchanged (10 files
compared), and no migration or column changed. `docker compose up` was healthy, and sample 01 was `APPROVED` 2.1 s
after submit. `python scripts/check.py`: 5.8 s. Mermaid output was random for three diagrams; a fixed seed (T044) cures it.
**Next:** commit A after the user's go-ahead (T029), then commit B: four system sections and diagrams (T030 on).
**Blockers:** None.

## 2026-12-21 — 003-local-gcp-documentation (review follow-ups)

**Done:** One local address list (`infra/local/README.md#addresses`); glossary `docs/system/06-glossary.md`;
`tests/repo/test_docs.py` checks links, anchors, compose ports and README identities in the fast gate; "On Google
Cloud" section in every service README. Fixed a stale rule-test path in `specs/testing-strategy.md`.
`python scripts/check.py` passed (5.9 s).
**Next:** 002 (continuous integration).
**Blockers:** None.

## 2026-12-21 — chore (documentation review)

**Done:** Requirements now show feature and status per FR and how each NFR is proven (NFR-12 reordered). Documented
eventkit's `GOOGLE_CLOUD_PROJECT` and `GOOGLE_MANAGED_KAFKA_AUTH_PRINCIPAL` and `PORT`; GCP LLD 4.16 sets
`GOOGLE_CLOUD_PROJECT`, which Cloud Run does not. Added local guide 9.11 (follow one claim). Fixed stale migrate and
samples-folder wording. 94 Markdown files, 0 broken links; `python scripts/check.py` passed.
**Next:** 002 (continuous integration).
**Blockers:** None.

## 2026-12-21 — 003-local-gcp-documentation (detailed design split)

**Done:** Shared behaviour (LLD 4.1–4.8, 4.12) moved to `docs/system/05-detailed-design.md`; the GCP LLD now holds only
Cloud Run, identities, observability and new 4.13–4.17 (Storage, Cloud SQL, Kafka, configuration and secrets, Gemini).
Deployment guide mounts `DATABASE_URL` as one secret. Definition of Done and CLAUDE.md require the doc updates listed
in `docs/README.md` (D-034). 94 Markdown files, 0 broken links; `python scripts/check.py` passed.
**Next:** 002 (continuous integration).
**Blockers:** None.

## 2026-12-21 — 004-documentation-source-of-truth

**Done:** Added a six-topic canonical-source map and six change-to-document guidance rows. Audited service READMEs,
shared contracts and runtime configuration; all 197 local Markdown links across 93 files resolve. `python
scripts/check.py` passed in 5.8 s; `docker compose build` built all 8 images; `git diff --check` passed. No staged files,
commit or cloud actions.
**Next:** 002 (continuous integration).
**Blockers:** None.

## 2026-12-21 — 003-local-gcp-documentation (numbered system track follow-up)

**Done:** Moved the shared system docs into `docs/system/`, numbered the local and GCP tracks, fixed current references
and verified all nine acceptance criteria. All 180 local Markdown links and heading anchors resolve; track filenames
match their README order. `python scripts/check.py` passed in 6.1 s; `docker compose build` built all 8 images;
`git diff --check` passed. No cloud actions, staged files or commit.
**Next:** 002 (continuous integration).
**Blockers:** none

## 2026-12-21 — 015-ui-refresh

**Done:** at the user's request, the web app moved to shadcn/ui with Tailwind 4 (D-030): app header with navigation and
icons, claims as cards, coloured status badges with words, cards for details, documents, history time line, review page
in two columns from 1024 px, decision form with large radio boxes. Texts, roles and focus unchanged; 106 old tests pass
unchanged, 6 new. One static CSS file; the Content-Security-Policy is unchanged. A cp1252 edit slip garbled "·" in one
file; repaired, recorded in learnings.
**Second look (same day):** the user found it boring. Dark sidebar and outcome panel in near-black with a lime accent,
Geist typeface bundled with the site (policy gains `font-src 'self'` only), claim cards with type icons, split sign-in
page, dark decision card. Checked with headless screenshots of a throwaway preview (sample data, deleted after) at 1440
and 390 px; fixed what they showed: sidebar ending at the first screen, review grid wider than a phone, uppercase row
headers, history dots off the line, empty dark block on the phone sign-in.
**Not done:** a click-through in a real browser with the extension; on the 045 list.
**Next:** 002 or Phase 3 (030).
**Blockers:** none

## 2026-12-21 — 003-local-gcp-documentation

**Done:** separated documentation into shared, local and Google Cloud tracks; moved the GCP HLD/LLD and diagrams under
`docs/gcp/`, added a local index and service-to-stand-in map, aligned service READMEs and moved links, and marked cloud
deployment as planned. All 79 Markdown files passed destination and heading-anchor checks; `python scripts/check.py`
passed in 6.0 s; `docker compose build` built all 8 images. No cloud actions or commits.
**Next:** 002 (continuous integration) or Phase 3 (030, Google Cloud; requires user approval).
**Blockers:** none

## 2026-12-21 — 023-human-review

**Done:** adjudicators and admins list and open the submitted claims of their groups, never their own (404); an
adjudicator approves or rejects with a note and says whether the AI was right, with corrections. One transaction saves
outcome, review, history and `claim.reviewed.v1`; the claimant sees "A person checked your claim" and *by staff*. The
adjudicator service keeps the feedback beside the unchanged AI result (consumer group `ai-feedback`). Web: staff list,
review page with the AI result beside the claim, decision form. Found and fixed: `model_dump(exclude_none=True)` dropped a
correction to null. Walked once in Docker through the API: 28 of 28 checks. Fast tests: claims-api 390, adjudicator 221,
web 106; gate 6.1 s. 21 of 26 criteria proven.
**Not done:** browser click-through (the Chrome extension was not connected), two decisions at once, all-or-nothing and
accuracy counts in PostgreSQL, Kafka and database outages: all in 045.
**Next:** 002 or Phase 3 (030).
**Blockers:** none

## 2026-12-21 — 022-outcome-saved-and-shown

**Done:** claims-worker saves each outcome with its history entry and AI report in one transaction, and logs claims
waiting too long; the claimant sees the outcome on the claim page within seconds, without `SUSPICIOUS_CONTENT`. In Docker
all samples ended as expected in about 1 s; 439 waiting outcomes from 021 were saved at start. Contract described first
(D-026); the AI report in the event is checked too (D-027). Vite 8 refused the contract once it changed; fixed. 16 of 21
criteria proven.
**Not done:** all-or-nothing against real PostgreSQL (AC-4), keyboard (AC-13), repeatable samples, adjudicator and database
outages (AC-18 to AC-20) in 045.
**Next:** spec for 023: human review. Open in between: 002.
**Blockers:** none

## 2026-12-21 — 021-adjudicator

**Done:** the adjudicator decides each submitted claim with the nine rules, asks the AI agent at most once per claim and
sends `claim.adjudicated.v1`. Samples 01 to 07 decided in Docker as expected, 0.2 to 0.7 s each; a repeated event changed
nothing. An earlier unrecorded session had left T011 to T024 failing; fixed (strict dates). 18 of 27 criteria proven.
**Not done:** first real Google token (AC-13) in 032; two instances, outages, stop during a claim and repeatable runs (AC-14
to AC-17, AC-23 to AC-26) in 045.
**Next:** spec for 022: save and show the outcome.
**Blockers:** none

## 2026-12-20 — 020-ai-agent

**Done:** private API that reports facts from documents, with a fake reader for the samples and a Gemini reader. Tried once in
Docker with samples 01 to 07.
**Not done:** no call has ever reached real Gemini (AC-12, in 032); cost per claim is an estimate.
**Next:** spec for 021, the adjudicator.
**Blockers:** none

## 2026-12-20 — 014-web-app

**Done:** website for claimants: sign in, new claim, list, one claim, finish a draft. Clicked through once in a real browser.
**Not done:** repeatable browser tests (AC-15, AC-16, AC-17, AC-23) wait for 045.
**Next:** spec for 020, the AI agent.
**Blockers:** none

## 2026-12-20 — 013-list-claims-and-download

**Done:** list of own claims, page by page; links to open documents, also for adjudicators of the group and admins. All
criteria proven; numbers in `tasks.md`.
**Not done:** that Cloud Storage obeys expiry and file name is checked in 032.
**Next:** spec for 014, the web app. The API part of Phase 1 is complete.
**Blockers:** none

## 2026-12-20 — 012-submit-claim

**Done:** submitting checks the files and saves claim and event together; claims-worker sends the event to Kafka. Outages
of Kafka, worker and storage tested. All criteria proven; numbers in `tasks.md`. Images can no longer contain old code.
**Not done:** nobody handles the event yet, so claims stay `SUBMITTED` until 021 and 022.
**Next:** spec for 013.
**Blockers:** none

## 2026-12-20 — 011-direct-document-upload

**Done:** claims-api returns signed upload addresses, also again for missing files. All criteria proven; numbers in `tasks.md`.
**Not done:** signing through Google and the refusals by the real Cloud Storage are unproven until 032.
**Next:** spec for 012.
**Blockers:** none

## 2026-12-20 — 010-sign-in-and-draft-claims

**Done:** claims-api checks Firebase tokens, applies permissions, and saves and reads draft claims. Migrations run by
themselves. All criteria proven, numbers in the feature's `tasks.md`.
**Not done:** `uploads` is empty until 011.
**Next:** spec for 011.
**Blockers:** none

## 2026-12-20 — chore: simpler folder structure

**Done:** 001 pushed. Structure simplified (D-017); gate, integration and end-to-end tests pass.
**Next:** user reviews spec 010.
**Blockers:** waiting for approval

## 2026-12-20 — 001-local-platform

**Done:** three roles, human review with AI feedback and replayable failures designed (docs 07, 08; D-012 to D-015).
Local platform and `libs/eventkit` built; all criteria proven, numbers in the feature's `tasks.md`.
**Not done:** Google sign-in for Kafka is tested only for its token format (030).
**Next:** spec for 010.
**Blockers:** none

## 2026-12-20 — 000-monorepo-foundation

**Done:** plan approved and built: gate, repository checks, three Python skeletons, web skeleton, images, Compose files,
end-to-end test. All criteria proven; numbers in the feature's `tasks.md`.
**Not done:** nothing left in scope. `claims_api/worker.py` waits for feature 012.
**Later the same day:** 000 pushed to the feature branch. Spec for 001 drafted.
**Next:** user reviews spec 001.
**Blockers:** waiting for approval

## 2026-12-20 — chore: redesign documents and spec-driven development

**Done:** SDD set up (D-001). Wrote `docs/` 01 to 06, `contracts/` (validated), service READMEs, sample claims and
their generator, roadmap, and the draft spec for 000. Decisions D-002 to D-008.
**Not done:** no service code, no cloud resources. `gcloud` commands in the docs have not been run.
**Later the same day:** spec 000 approved, earlier uploader backed up and removed, real names removed, plan 000 drafted.
Diagrams of the high- and low-level design redrawn as SVG (`docs/diagrams/`), on user feedback that the flow was unclear.
**Next:** user reviews plan 000.
**Blockers:** waiting for plan approval.
