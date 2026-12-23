# Claims Reimbursement Platform — Architecture

> Short working reference for people changing code. The reasoning is in `docs/`. Each feature's verify step updates
> this file with what it established.

**Last updated:** 2026-12-22 (feature 044: admin page)

## Directory Layout

```
services/             web, claims-api (including claims-worker), adjudicator, ai-pre-adjudication, data-uploader: everything that runs
shared/contracts/     API and event definitions: the only data services share
shared/eventkit/      Kafka, outbox and logging helpers; no business logic
infra/                local/ stand-ins, terraform/ for Google Cloud, status.py, deploy.py, cloud_users.py
tests/                e2e/ whole system, repo/ rules of this repository, samples/ fictional claims
specs/                features, roadmap, memory/
compose.yaml          The whole system on one machine
```

Full tree, ownership and team rules: [docs/shared/02-repository-and-teams.md](../docs/shared/02-repository-and-teams.md).

## Documentation Tracks

The documentation entry point is [docs/README.md](../docs/README.md). The platform is four systems (Claims, Integration,
AI pre-adjudication, Adjudication), each with one page in [`docs/systems/`](../docs/systems/README.md) that holds its design
(API, states, tables, events, rules; section numbers 4.1 to 4.7 and 4.12 are stable). Shared requirements, roles,
repository rules, failure behavior and the glossary are in [`docs/shared/`](../docs/shared/README.md). Local setup and testing are in [`docs/local/`](../docs/local/README.md); the Google
Cloud architecture, HLD, cloud-only LLD and deployment material are in [`docs/gcp/`](../docs/gcp/README.md). On
Google Cloud the platform exists only between up and down; it ran there completely on 2026-12-23.

Systems and their services: Claims = web, claims-api, claims-worker; Integration = Kafka topics, `shared/contracts`,
`shared/eventkit`; AI pre-adjudication = data-uploader, ai-pre-adjudication (reports facts only); Adjudication = adjudicator. Each service
README names its system; `tests/repo/test_systems.py` checks this. Every diagram in `docs/gcp/diagrams/` is drawn by
`scripts/draw_diagrams.py` (Python standard library only); `tests/repo/test_diagrams.py` refuses Mermaid (D-037).

## Main Modules and Contracts

| From → to | Contract |
| --- | --- |
| web → claims-api | `shared/contracts/openapi/claims-api.v1.yaml` |
| claims-worker → Kafka → adjudicator and data-uploader | `shared/contracts/events/claim.submitted.v1.schema.json` |
| data-uploader → Kafka → adjudicator (`ai-results`) | `shared/contracts/events/claim.pre-adjudicated.v1.schema.json` |
| data-uploader → ai-pre-adjudication | `shared/contracts/openapi/ai-pre-adjudication.v1.yaml` |
| adjudicator → Kafka → claims-worker | `shared/contracts/events/claim.adjudicated.v1.schema.json` |
| claims-api → Kafka → adjudicator (`ai-feedback`) | `shared/contracts/events/claim.reviewed.v1.schema.json` |
| every worker (eventkit) → Kafka → claims-worker (`failed-event-list`) | `shared/contracts/events/failed-event.changed.v1.schema.json` |
| claims-api → Kafka → the worker that failed (`…-actions`) | `shared/contracts/events/failed-event.action-requested.v1.schema.json` |

Inside a service there are plain modules, no nested layers (D-017). `routes.py` and `worker.py` start work, `claims.py`
or its equivalent does it, `database.py` and `storage.py` talk to the outside. `rules.py` is pure and imports none of them.

## What exists (features 000 to 005, 010–015, 020–024, 030 and 044)

- claims-api: `createClaim`, `getClaim`, `listClaims`, `renewUploadUrls`, `submitClaim`, `getDownloadUrl`, health.
  `Caller.reviews` says which types of other people's submitted claims somebody may see; use it in queries. Only
  `storage.py` talks to Cloud Storage, in its own threads and after the database connection is given back. A route
  asks for a permission with `allowed("…")` from `auth.py`, or is `@public`. Errors: raise `Problem` from `errors.py`.
  Tables in `database.py`, migrations by Alembic, run by the one-shot container `claims-db-migrate`. Integration tests
  compare every answer with the contract by themselves.
- claims-worker: same image, `python -m claims_api.worker`. Its parts: two consumers for failed events (044, below), eventkit's outbox relay, eventkit's consumer of
  `claim.adjudicated.v1` with `results.py` (check, then save outcome, history and AI report in one transaction through
  `Database.save`), and `stuck.py`, which logs claims waiting too long. Only it talks to Kafka, never the API.
- ai-pre-adjudication: `main.py` (endpoint) → the LangGraph graph in `graph.py` → `documents.py` (download, pages) → a reader (`fake.py` or `gemini.py`, chosen by
  `AI_PROVIDER`) → `facts.py` (cents, valid invoice) → `compare.py` (claim beside documents). Both readers fill in the same form, `Seen`. It does not use eventkit,
  so it has its own `logs.py` with the same format.
- data-uploader (024): `service.py` runs eventkit's consumer and outbox relay, and the export. Per claim, `runs.py` opens a run, copies the
  documents (`copies.py`), asks the agent (`pre_adjudication.py`), then saves result and event in one transaction. No transaction is
  open during copies or the call. `bigquery.py` sends finished runs from our own database.
- adjudicator: `service.py` runs eventkit's consumers and outbox relay. `adjudication.py` keeps the claim or the AI's report, whichever
  arrives, in one row, and decides with the pure `rules.py` once both are there. Keep, decide and send are one transaction with a row
  lock in `database.py`. It never calls the AI. `messages.py` checks what arrives and builds `claim.adjudicated.v1`. Migrations run in
  `adjudication-db-migrate`. Healthy while the ready file exists; stops on SIGTERM.
- web: one static page. nginx sends unknown paths to `index.html`, and answers `/health/live` itself. It fills the public
  settings (`/config.json`) and the Content-Security-Policy from environment variables, so one image runs everywhere.
- Human review (023): claims-api `reviews.py` serves the staff endpoints; every staff query goes through
  `database.staff_may_see` (submitted, in the caller's groups, never their own). A decision writes `claim_reviews`,
  history and `claim.reviewed.v1` in one transaction. The adjudicator's feedback consumer, `feedback.py` (group
  `ai-feedback`), keeps it in `assessment_feedback`. The web reads the role from the token's claims; `features/reviews/`.
- Users (044): claims-api `users.py` creates users and changes access; only `firebase.py` touches accounts. The order is fixed: record `STARTED`, Firebase,
  then `DONE` or `FAILED`, one change at a time by a lock in PostgreSQL, never one's own. `auth.py` refuses staff tokens older than `access_ended`.
- Failed events (044): eventkit reports every change of a dead event, without content, through the outbox. claims-worker keeps the newest state in
  `failure_reports` for the admin page. A replay goes back as an event, and `FailureActions` in the service that failed carries it out. A new consumer
  group must be listed in `GROUPS` of `failures.py` in claims-api. The web pages are in `features/admin/`.
- web (015): pages are built from shadcn/ui components in `src/components/ui/` and Tailwind CSS, compiled to one static
  CSS file. Shared page parts (`Page`, `ErrorBox`, `Status`, `Loading`) are in `parts.tsx`; `Section`, `History`,
  `Documents` and `ClaimCards` are reused by claimant and staff pages.
- web: the browser talks only to claims-api, Firebase and storage. Only `session.ts` knows Firebase, only `api.ts` the API.
- Local ports, on 127.0.0.1 only: web 5173, claims-api 8080, ai-pre-adjudication 8090. All containers listen on 8080.
- `shared/eventkit`: outbox relay, consumer, failed events with replay, logs and traces. How to use it: its `README.md`.
  The consumer runs its own delayed retries. Dead-letter copies go through the outbox, so run a relay beside it.
- `infra/local/`: Kafka, PostgreSQL, storage and sign-in stand-ins, test users. Addresses: its `README.md`.
- A service image gets eventkit through the named build context `eventkit`.
- `scripts/check.py` finds projects by folder under `services/` and `shared/`. A test fails if a service is missing from
  `compose.yaml` or a new top-level folder appears.
- `.github/workflows/` (002): one small workflow per service, one for eventkit, one for Terraform and one for the repository checks, all
  calling `check.yml`. Each always starts; `scripts/changed.py` decides whether the change affects its project. A new
  service, or a new shared folder a service uses, must be listed there; `tests/repo/test_workflows.py` names what is
  missing. All seven checks must pass before a pull request is merged into `main`; the owner may push directly (D-040).
- `deploy.yml` (031): called by the five service workflows after a passed check of a push to `main`, and by `release.yml` (the button).
  The only workflow that may sign in to Google Cloud; it runs `infra/deploy.py`. For data-uploader it only stores the image (D-049).
- `infra/terraform/` (030): `base` (APIs, identities, roles, image store, sign-in) is applied once and kept; `demo` (Kafka, two
  database instances, secrets, two document buckets, services, workers, data-uploader's machine) is created before a demo and destroyed after it. Separate states in a private bucket.
  A new kind of resource must be listed in LLD 4.18, and passwords go only into write-only arguments
  (`tests/repo/test_terraform.py`). The project belongs to an organization, whose policies apply (D-043).
- `infra/status.py` (030): asks Google Cloud what runs and what it costs; reads only. Run it after every cloud session.
- `infra/cloud_users.py` (033): creates, renews or removes the five test users on Google Cloud, with the operator's own sign-in. It takes
  them from `DEFAULT_USERS` in `infra/local/setup.py`, so local and cloud users stay the same, and touches only its five fixed IDs (D-046).

## Conventions

- **Names:** service folders `kebab-case`, Python packages `snake_case`, topics `<entity>.<past-tense>.v<N>`.
- **IDs:** UUIDs. **Money:** whole cents with the suffix `_cents`. **Time:** UTC, ISO 8601.
- **Errors:** RFC 9457 `application/problem+json` with a stable `code`.
- **Configuration:** environment variables read once at start; a missing one stops the process.
- **Logs:** JSON to stdout with `service`, `claim_id`, `event_id`, trace ID. See Constitution IX for what never to log.
