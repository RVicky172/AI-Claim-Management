# claims-api

**Owner:** Claims team · **Status:** everything a claimant needs works (010 to 013), outcomes are saved and shown (022), staff review them (023)

Public REST API for claims, plus the **claims-worker**, which runs from the same image: it publishes
`claim.submitted.v1`, saves the outcome from `claim.adjudicated.v1` and reports claims that wait too long for it.

| | |
| --- | --- |
| Provides | [claims-api.v1.yaml](../../shared/contracts/openapi/claims-api.v1.yaml), [claim.submitted.v1](../../shared/contracts/events/claim.submitted.v1.schema.json) |
| Consumes | [claim.adjudicated.v1](../../shared/contracts/events/claim.adjudicated.v1.schema.json), consumer group `claims-results` |
| Data | `claims` database, documents bucket |
| Does not | Decide claims, call the AI agent, handle file bytes from users |

Design: [GCP LLD](../../docs/gcp/03-low-level-design.md) 4.1 to 4.5. The local service workflow is in the
[local development guide](../../docs/local/01-development-and-testing.md#95-working-on-a-python-service). Folder layout:
[repository guide](../../docs/system/02-repository-and-teams.md).

## Settings

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://user:password@host/claims` |
| `GCP_PROJECT` | Firebase project whose tokens are accepted |
| `ALLOWED_ORIGINS` | Addresses of the website, separated by commas |
| `DOCUMENTS_BUCKET` | Bucket for the documents |
| `STORAGE_EMULATOR_HOST`, `STORAGE_PUBLIC_URL` | Local only: how this service, and how the browser, reach the storage stand-in |
| `FIREBASE_AUTH_EMULATOR_HOST` | Local only. The service refuses to start with any local setting on Cloud Run. |

claims-worker needs only `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH` (`none` or `google`), and optionally:

| Variable | Meaning |
| --- | --- |
| `READY_FILE` | Exists while the worker runs; the health check looks for it |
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

## Change a table

Edit `claims_api/database.py`, then with `DATABASE_URL` set: `uv run alembic revision --autogenerate -m "what changed"`.
Read the new file in `migrations/versions/`. Never edit a migration that others may already have used.

## Rules

- A new endpoint needs `Depends(allowed("..."))` or `@public`; the gate fails without. Permissions are in `auth.py`.
- Package `claims_api`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Plain modules, listed in the [repository guide](../../docs/system/02-repository-and-teams.md#62-inside-a-service). `rules.py` does no I/O.
- Every endpoint must exist in `shared/contracts/openapi/claims-api.v1.yaml` with the same `operationId`; a test checks it.
- Never accept file bytes. Never put a file name in an object path. Never log tokens or signed URLs.
- Check: `python scripts/check.py claims-api` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
