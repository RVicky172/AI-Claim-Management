# claims-api

**Owner:** Claims team · **Status:** everything a claimant needs works (010 to 013), outcomes are saved and shown (022), staff review them (023), admins manage users and failed events (044)

Public REST API for claims, plus the **claims-worker**, which runs from the same image: it publishes
`claim.submitted.v1`, saves the outcome from `claim.adjudicated.v1`, reports claims that wait too long for it, and keeps the list of failed events.

| | |
| --- | --- |
| Provides | [claims-api.v1.yaml](../../shared/contracts/openapi/claims-api.v1.yaml), [claim.submitted.v1](../../shared/contracts/events/claim.submitted.v1.schema.json), [claim.reviewed.v1](../../shared/contracts/events/claim.reviewed.v1.schema.json), [failed-event.action-requested.v1](../../shared/contracts/events/failed-event.action-requested.v1.schema.json) |
| Consumes | [claim.adjudicated.v1](../../shared/contracts/events/claim.adjudicated.v1.schema.json), consumer group `claims-results`; [failed-event.changed.v1](../../shared/contracts/events/failed-event.changed.v1.schema.json), group `failed-event-list`; its own requests, group `claims-worker-actions` |
| Data | `claims` database, documents bucket |
| Does not | Decide claims, call AI pre-adjudication, handle file bytes from users |

**System:** [Claims](../../docs/systems/claims/README.md). Design: 4.1 to 4.4 there, events in [Integration 4.5](../../docs/systems/integration/README.md#45-event-processing); on Google Cloud [GCP LLD](../../docs/gcp/03-low-level-design.md) 4.13 to 4.16. The local service workflow is in the
[local development guide](../../docs/local/01-development-and-testing.md#95-working-on-a-python-service). Folder layout:
[repository guide](../../docs/shared/02-repository-and-teams.md).

## Settings

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://user:password@host/claims` |
| `GCP_PROJECT` | Firebase project whose tokens are accepted |
| `ALLOWED_ORIGINS` | Addresses of the website, separated by commas |
| `DOCUMENTS_BUCKET` | Bucket for the documents |
| `STORAGE_EMULATOR_HOST`, `STORAGE_PUBLIC_URL` | Local only: how this service, and how the browser, reach the storage stand-in |
| `FIREBASE_AUTH_EMULATOR_HOST` | Local only. The service refuses to start with any local setting on Cloud Run. |
| `PORT` | HTTP port, default 8080. Cloud Run sets it. |

claims-worker needs only `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH` (`none` or `google`), and optionally:

| Variable | Meaning |
| --- | --- |
| `READY_FILE` | Exists while the worker runs; the local health check looks for it |
| `READY_PORT` | 8081 on Google Cloud. This port opens when all three consumers have their place in Kafka and the database answers. |
| `STUCK_AFTER_MINUTES` | A claim `SUBMITTED` for longer is logged as `claim_stuck`. Default 15, at least 1. |
| `STUCK_CHECK_MINUTES` | Time between those checks, the first at start. Default 5, at least 1. |

A wrong value stops claims-worker at start and names the setting.

## Outcomes

`results.py` checks each `claim.adjudicated.v1` against its schema (a wrong one is dead) and saves it in one transaction:
status, `claims.decision` (every reason code), `claims.assessment` (the AI report as received, for staff only) and a
history entry by `system`. Only a `SUBMITTED` claim changes; a decided one is left as it is with a warning, and an
unknown claim or a draft makes the event dead. The claimant's view leaves out `SUSPICIOUS_CONTENT`.

## Human review

`reviews.py` serves the staff endpoints: `listReviewClaims`, `getReviewClaim` (`review:read`) and `decideReviewClaim`
(`review:decide`). Every staff query uses `staff_may_see`: submitted, in the caller's groups, never their own claim;
anything else is 404. A decision locks the claim, saves one `claim_reviews` row, a history entry with the note and
`claim.reviewed.v1` (without the note) in the outbox, all in one transaction. A second decision is 409.

## Users and failed events, for admins

`users.py` lists, creates and changes users. Each change is recorded before Firebase is changed, one at a time, never one's own. Only
`firebase.py` talks to Firebase about users. `auth.py` refuses a staff token from before access was taken away.

`failures.py` keeps the newest state of every failed event (claims-worker), and lists, replays and discards them (claims-api). A new consumer
group in any service must be added to its `GROUPS`; a repository test names a missing one.

Admins see the email address of a reviewer, adjudicators "you" or "another adjudicator" (`with_names` in `reviews.py`).

## Change a table

Edit `claims_api/database.py`, then with `DATABASE_URL` set: `uv run alembic revision --autogenerate -m "what changed"`.
Read the new file in `migrations/versions/`. Never edit a migration that others may already have used.

## On Google Cloud

Target values; nothing is deployed yet (features 030 to 032). The canonical source is the [GCP LLD](../../docs/gcp/03-low-level-design.md) 4.9 (runtime), 4.10 (identity) and 4.16 (settings); change it there first.

| | claims-api | claims-worker |
| --- | --- | --- |
| Runs as | Cloud Run service, public; the API checks every token | Cloud Run worker pool, no URL |
| Size | 1 CPU, 512 MiB; 0 to 2 instances; concurrency 80; timeout 30 s | 1 CPU, 512 MiB; 1 instance, 0 when idle |
| Network | No VPC access | Direct VPC egress, for Kafka |
| Identity | `sa-claims-api`: Cloud SQL Client, Storage Object Creator and Viewer on the bucket, Token Creator on itself, `claimsUserAdmin` (044, not applied yet) | `sa-claims-worker`: Cloud SQL Client, Managed Kafka Client |
| Settings | `GCP_PROJECT`, `ALLOWED_ORIGINS`, `DOCUMENTS_BUCKET`, `GOOGLE_CLOUD_PROJECT`; no emulator settings | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, `READY_PORT=8081`, `GOOGLE_CLOUD_PROJECT` |
| Secrets | `DATABASE_URL` from `claims-database-url` | `DATABASE_URL` from `claims-database-url` |

## Rules

- A new endpoint needs `Depends(allowed("..."))` or `@public`; the gate fails without. Permissions are in `auth.py`.
- Package `claims_api`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Plain modules, listed in the [repository guide](../../docs/shared/02-repository-and-teams.md#62-inside-a-service). `rules.py` does no I/O.
- Every endpoint must exist in `shared/contracts/openapi/claims-api.v1.yaml` with the same `operationId`; a test checks it.
- Never accept file bytes. Never put a file name in an object path. Never log tokens, signed URLs, passwords, email addresses or notes.
- Check: `python scripts/check.py claims-api` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
