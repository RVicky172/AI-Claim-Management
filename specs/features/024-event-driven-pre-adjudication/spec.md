# 024 — Event-Driven AI Pre-Adjudication

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 2.5 · **Created:** 2026-12-22 · **Owner:** AI team

## Summary

Today the adjudicator calls the AI itself and waits for its answer. With this feature, AI pre-adjudication becomes an integration of its
own beside the claims platform. A new service, **data-uploader** ("the worker" below), runs in containers on one virtual machine. As soon as
a claim is submitted, it hears `claim.submitted.v1` in its own consumer group, takes the claim's data and document links from it, copies the
documents into its own bucket, sends everything to the agent on Cloud Run, stores the complete result in BigQuery and reports the facts
back as a new event. The adjudicator decides with the same rules as before, and
claimants and staff see the same pages. The agent keeps its API and is rebuilt as a LangGraph graph.

This feature builds and proves everything locally, and writes the Terraform code. Creating it on Google Cloud is feature 034.

## User Stories

- **US-1:** As the project owner, I want the AI part separate from the main platform, so that either can be changed, stopped or replaced alone.
- **US-2:** As the AI team, I want our own copy of the documents, so that we need no access to the claims bucket after the copy.
- **US-3:** As an analyst, I want every AI result and every step of the agent in BigQuery, so that they can be used at any later time.
- **US-4:** As an adjudicator (a person), I want to see the same AI report as today, with no change in how I work.
- **US-5:** As a developer, I want the whole flow in Docker, without a Google account.

## Acceptance Criteria

"Unit" means a fast test inside `python scripts/check.py`. "Manual" means tried once in Docker, with the result recorded in `tasks.md`.
A **run** is the AI's work on one claim.

### Listen and copy

- [x] **AC-1:** Given a submitted claim, when the worker runs, then it receives `claim.submitted.v1` in the consumer group `data-uploader`.
      The group `adjudicator` receives the same event independently. _(manual)_
- [x] **AC-2:** All details of the claim that the run needs come from the event. The worker calls no claims API and reads no claims database.
      _(unit: settings and boundaries)_
- [x] **AC-3:** Each document is copied in exactly the version named in the event to `claims/{claim_id}/{document_id}` in the worker's own bucket.
      The original is not changed. _(unit; manual)_
- [x] **AC-4:** Repeating the event, or stopping between two copies, ends with exactly one copy of each document. _(unit)_

### Ask the agent

- [x] **AC-5:** The agent gets the whole claim (ID, type, provider, service date, amount, currency, time of submission) and the addresses of the
      copies, but no claimant ID. The model that reads the documents is not shown the claimed provider, date or amount, so that it cannot
      repeat them instead of reading. _(unit)_
- [x] **AC-6:** The agent accepts only documents in the worker's bucket. _(unit)_
- [x] **AC-7:** The agent is a LangGraph graph with the steps load, extract, check, compare and report. For all sample documents its
      facts are the same as before this feature. _(unit)_
- [x] **AC-8:** An answer in the wrong form is asked for at most once more, and every request ends within 40 seconds. _(unit)_
- [x] **AC-9:** The answer has one new optional field, `trace`: name, attempt, result, duration and token counts of each step. It never contains
      document text or a prompt. _(unit; contract)_
- [x] **AC-25:** The step *compare* sets the claimed provider, date, amount and currency beside those found in the documents and says for each
      whether they agree. This `comparison` is stored in BigQuery. It is information only: the adjudicator's rules do not use it. _(unit; contract)_
- [x] **AC-10:** Nothing is sent to LangSmith or any other tracing service, even if somebody sets its environment variables. _(unit)_

### Report back and decide

- [x] **AC-11:** Each run ends with exactly one logical `claim.pre-adjudicated.v1`, saved in the same transaction as the result. _(unit; contract)_
- [x] **AC-12:** If the agent has no usable answer after 3 attempts, or a document cannot be read, the event says `UNAVAILABLE` with a code, and the
      claim becomes `NEEDS_REVIEW`. _(unit)_
- [x] **AC-13:** The adjudicator decides when it has both the claim and the AI's report, whichever arrives first, once per claim. _(unit)_
- [x] **AC-14:** A claim that is too old is still rejected at once, without waiting for the AI. _(unit)_
- [x] **AC-15:** The adjudicator no longer calls the AI: its address and sign-in settings are gone. _(unit)_
- [x] **AC-16:** `claim.submitted.v1`, `claim.adjudicated.v1`, the claims API and the web pages are unchanged. All eight samples get the expected
      outcome. _(unit; manual)_
- [x] **AC-26:** An adjudicator (a person) finds the submitted claim, its outcome and the AI's facts on today's staff pages, and can approve, reject or
      change the outcome exactly as before. _(manual)_
- [x] **AC-17:** While the worker is stopped, claims stay `SUBMITTED`; after its restart all are decided. _(manual)_

### BigQuery

- [x] **AC-18:** Each finished run, `UNAVAILABLE` included, gives one row in `runs`, and each completed run one row per step in `agent_steps`: facts, confidence, model,
      prompt version, documents, times and tokens. _(unit; manual)_
- [x] **AC-19:** While BigQuery does not answer, claims are still decided. Its rows wait in the worker's database and are sent later. _(unit)_
- [x] **AC-20:** A row sent twice counts once in the view `results`. _(unit: same insert ID; manual)_
- [x] **AC-21:** BigQuery holds no claimant ID, email address, file name, description or complete document text. _(unit)_

### Local and cloud

- [x] **AC-22:** `docker compose up --build --wait` starts the complete flow without a Google account, with a stand-in for BigQuery. One command shows
      the stored results. _(manual)_
- [x] **AC-23:** The Terraform code describes the virtual machine with a fixed internal address and no public one, its identity, the bucket and
      the dataset. Nothing is created on Google Cloud in this feature. _(unit: mocked Terraform tests)_
- [x] **AC-24:** `infra/status.py` lists the virtual machine and its disks with their hourly cost. _(unit)_

## Non-Functional Requirements

- **Speed:** NFR-2 stays: 95% of claims are decided within 60 seconds. `python scripts/check.py` stays under 10 seconds.
- **Security:** the worker has its own identity and may only read the claims bucket. The agent loses its right on that bucket. The virtual machine
  accepts no connection from the internet.
- **Cost:** the virtual machine is the only new part billed by the hour, and `down` deletes it. The dataset stays; it costs nothing while small.
- **Failures:** the rules in `docs/shared/04-failure-handling.md` apply to the new service without exception.

## Out of Scope

- Creating anything on Google Cloud (034), and real Gemini calls (032).
- The admin page (044), which is the next feature of this phase.
- Running the AI again for a decided claim, or comparing two models.
- More agents, tools or a conversation inside the graph. LangGraph's own storage of its state (checkpoints) is not used.
- Dashboards on BigQuery (043).

## Open Questions

Answered by the user on 2026-12-22:

- **Q1** The result returns as an event, and the adjudicator's rules decide.
- **Q2** The agent becomes a LangGraph graph now.
- **Q3** Local first. The Terraform code is written, and nothing is created without a go-ahead.
- **Q4** One review of spec, plan and tasks together, then the code.

Defaults, valid unless the review changes them:

- **Q5** Kafka does not register consumers by IP address. The worker connects to Kafka and names its group; Google checks its identity and network.
  The machine still gets a fixed **internal** address, so that it can be recognised. It gets no public one.
- **Q6** The BigQuery dataset survives `down`, unlike everything else that holds data (D-041), because results must stay available. The copied
  documents do not: they are deleted with the demo or after 30 days, like the originals.
- **Q7** The worker has a small PostgreSQL of its own, beside it on the virtual machine. Safe events need a transaction, which BigQuery does not offer.

## Changelog

- 2026-12-22 — Created.
- 2026-12-22 — Changed on the user's request before approval: the service is called `data-uploader`; the agent gets the whole claim (AC-5) and
  compares it with the documents (AC-25); the unchanged staff flow has its own criterion (AC-26).
- 2026-12-22 — Approved by the user, with the defaults Q5 to Q7.
- 2026-12-22 — AC-18 made exact: the agent sends its steps only with an answer, so an `UNAVAILABLE` run has no rows in `agent_steps`.
- 2026-12-22 — Implemented: every criterion proven by a fast test or tried in Docker. Google Cloud follows in 034, slow tests in 045.
