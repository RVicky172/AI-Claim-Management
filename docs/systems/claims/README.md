# Claims system

Part of the [four systems](../README.md).

## Purpose

Takes a claim from a signed-in person, keeps it and its documents, and shows its outcome. It is the only system people use.

## Services

| Service | Runs as | README |
| --- | --- | --- |
| web | React app served by nginx | [services/web](../../../services/web/README.md) |
| claims-api | Public REST API | [services/claims-api](../../../services/claims-api/README.md) |
| claims-worker | Second process of the claims-api image: sends the outbox to Kafka, saves outcomes, reports stuck claims, keeps the list of failed events | [services/claims-api](../../../services/claims-api/README.md) |

Owners: Web team (web) and Claims team (claims-api, claims-worker).

## Data it owns

- The `claims` database: claims, documents, history, human reviews, changes of access, the list of failed events, and eventkit's `outbox`, `processed_events` and
  `failed_events` ([4.4](#44-claims-database)).
- The documents bucket `claims-documents`: the uploaded files. claims-api creates and reads them; AI pre-adjudication
  may only read them.
- Sign-in through Firebase Authentication; roles and groups come with the token. Only claims-api changes users, for an admin
  ([users and access 7.4](../../shared/03-users-and-access.md#74-where-the-information-lives)).

## Produces and consumes

| Direction | What | Contract |
| --- | --- | --- |
| Provides to web | The REST API | [claims-api.v1.yaml](../../../shared/contracts/openapi/claims-api.v1.yaml) |
| Produces | `claim.submitted.v1`, through the outbox | [schema](../../../shared/contracts/events/claim.submitted.v1.schema.json) |
| Produces | `claim.reviewed.v1`, when a person decides | [schema](../../../shared/contracts/events/claim.reviewed.v1.schema.json) |
| Consumes | `claim.adjudicated.v1`, consumer group `claims-results` | [schema](../../../shared/contracts/events/claim.adjudicated.v1.schema.json) |
| Consumes | `failed-event.changed.v1` of every service, consumer group `failed-event-list` | [schema](../../../shared/contracts/events/failed-event.changed.v1.schema.json) |
| Produces | `failed-event.action-requested.v1`, when an admin replays or discards; claims-worker reads its own with group `claims-worker-actions` | [schema](../../../shared/contracts/events/failed-event.action-requested.v1.schema.json) |
| Dead letters | `claims.dead-letter.v1` | [schema](../../../shared/contracts/events/claims.dead-letter.v1.schema.json) |

## Never

- Decides a claim by itself. The adjudicator's rules decide; a person's decision is only recorded here.
- Calls AI pre-adjudication, or reads the `adjudication` database.
- Passes file bytes through the API: browsers upload straight to storage with signed URLs ([4.2](#42-upload-and-submit)).
- Shows a claimant the AI result or the code `SUSPICIOUS_CONTENT`.
- Lets an admin change their own access, or changes anybody's access without a record.
- Shows the content of a failed event, or repairs it in another service's database.

## Settings

Each service README is the one list of its settings: [web](../../../services/web/README.md#settings) and
[claims-api and claims-worker](../../../services/claims-api/README.md#settings).

## Local and Google Cloud

- **Local:** the compose services `web`, `claims-api`, `claims-worker` and `claims-migrate`, with PostgreSQL, the
  storage stand-in and the sign-in emulator. Addresses: [local platform](../../../infra/local/README.md#addresses).
- **Google Cloud (planned):** Cloud Run for web, claims-api and claims-worker; Cloud SQL; Cloud Storage; Firebase
  Authentication. See [GCP HLD 3.2](../../gcp/02-high-level-design.md#32-services) and
  [GCP LLD 4.9](../../gcp/03-low-level-design.md#49-cloud-run-settings), [4.13](../../gcp/03-low-level-design.md#413-cloud-storage) and
  [4.14](../../gcp/03-low-level-design.md#414-cloud-sql).

## Design

Section numbers are stable: code, specs and other documents refer to them.

### 4.1 REST API

Principles: nouns in paths, `/v1` prefix, JSON, RFC 9457 errors with a stable `code`, cursor pagination, and
`Idempotency-Key` where a repeat would create something.

| Method and path | Who | Success | Main errors |
| --- | --- | --- | --- |
| `POST /v1/claims` | Claimant | 201 draft + upload URLs | 403 staff, 409 key reused with another body, 422 |
| `GET /v1/claims` | Claimant | 200 own claims | 403 staff, 422 wrong cursor |
| `GET /v1/claims/{id}` | Owner, claimant | 200 | 403 staff, 404 |
| `POST /v1/claims/{id}/upload-urls` | Owner, claimant | 200 fresh URLs | 403 staff, 409 not a draft |
| `POST /v1/claims/{id}/submit` | Owner, claimant | 202 | 403 staff, 409 files missing, 422 file content wrong |
| `GET /v1/claims/{id}/documents/{doc}/download-url` | Owner as claimant, adjudicator (their groups), admin | 200 five-minute URL | 404, 409 not submitted |
| `GET /v1/reviews/claims` | Adjudicator (their groups), admin | 200 list | 403, 422 wrong cursor or filter |
| `GET /v1/reviews/claims/{id}` | Adjudicator (their groups), admin | 200 claim, AI result, review | 403, 404 |
| `POST /v1/reviews/claims/{id}/decision` | Adjudicator (their groups) | 200 | 403, 404, 409 not decided or already reviewed, 422 |
| `GET /v1/admin/users`, `GET /v1/admin/users/{id}` | Admin | 200 users; one user with all changes | 403, 404 |
| `POST /v1/admin/users` | Admin | 201 with the first password, shown once | 403, 409 address in use, 422 |
| `POST /v1/admin/users/{id}/access` | Admin, not for themselves | 200 | 403 own access, 404, 409 changed meanwhile, 422 |
| `GET /v1/admin/failures`, `GET /v1/admin/failures/{id}` | Admin | 200 failed events; one with its history | 403, 404 |
| `POST /v1/admin/failures/{id}/actions` | Admin | 202 replay or discard requested | 403, 404, 409 not open, 422 |

**Staff views** never include the caller's own claims: such a claim is 404 there, as if it did not exist. Drafts and
types outside the caller's groups are 404 too. The check is one SQL condition, `staff_may_see`, used by every staff query.

**Lists** continue after the last claim shown (`next_cursor` holds its time and ID), so new claims do not move later pages.

**Documents** open in the browser through a signed link: 5 minutes, only the version checked at submit, only after submit.

`submit` is an action rather than `PATCH status=SUBMITTED` because it checks files and starts work; clients must not
set status directly.

**Changing access** touches two systems without a shared transaction, so the record comes first: check the caller and the expected old values in
Firebase → save the record as `STARTED`, and if access is taken away the time in `access_ended` → change Firebase → `DONE` or `FAILED`. A
lock in PostgreSQL allows one change at a time. Because nobody can change themselves, one admin always remains.

**Access.** A verified Firebase token gives the user ID, role and groups. For staff, `access_ended` says whether it still counts. Permissions, groups and the order of checks are in
[users and access](../../shared/03-users-and-access.md).

### 4.2 Upload and submit

![Create, upload and submit, with error cases](../../gcp/diagrams/10-submit.svg)

1. claims-api creates `claims/{claim_id}/{document_id}`. User file names are stored only in the database.
2. It returns a V4 signed `PUT` URL, valid for 10 minutes, that fixes three headers:
   - `Content-Type`: the declared type
   - `x-goog-content-length-range: n,n`: Cloud Storage refuses any size other than the declared `n` bytes
   - `x-goog-if-generation-match: 0`: the object can be created once and never replaced. After a wrong upload the
     claimant starts a new claim.
3. On submit the API reads each object's metadata and its first 16 bytes. It checks size, total size and file signature
   (`%PDF-`, PNG or JPEG, at the very start), then saves the object's **generation**, which is its exact version.

Cloud Storage enforces the three headers. The local stand-in ignores them; see the
[local platform](../../../infra/local/README.md#what-the-stand-ins-do-not-copy). How URLs are signed without a key, and
how long files are kept, on Google Cloud: [GCP LLD 4.13](../../gcp/03-low-level-design.md#413-cloud-storage).

### 4.3 Claim states

![Claim states](../../gcp/diagrams/12-claim-states.svg)

Every change is `UPDATE ... WHERE status = <expected>`. Zero rows updated means somebody else got there first, so a
late or repeated event cannot overwrite a final outcome.

### 4.4 Claims database

Two PostgreSQL databases and two users with no access to each other's database. Locally they run in one
`postgres:16` container; on Google Cloud in one Cloud SQL instance each
([GCP LLD 4.14](../../gcp/03-low-level-design.md#414-cloud-sql)).

**`claims` database**, owned by claims-api

![Tables of the claims database](../../gcp/diagrams/13-claims-database.svg)

- `claims`: unique (`claimant_id`, `idempotency_key`); index (`claimant_id`, `created_at` descending, `id`) for lists;
  partial index `ix_claims_waiting` on `submitted_at` where `status = 'SUBMITTED'`, for the stuck-claim check.
- `claims.decision` (JSONB): the outcome with every reason code, `decided_by`, `decided_at` and `adjudication_id`. Null
  exactly while the claim is `DRAFT` or `SUBMITTED` (check `ck_claims_decision`). Claimants get it without
  `SUSPICIOUS_CONTENT` and without `adjudication_id`.
- `outbox`: partial index on rows where `sent_at` is null.
- `claims.assessment` (JSONB): copy of the AI result exactly as received, for adjudicators; null or an object. Claimants
  never receive it: their models have no field for it.
- `claim_reviews`: one human review per claim (unique `claim_id`): who, when, outcome before and after, amount, reason,
  note and the feedback on the AI. Checks keep the outcome, amount and verdict valid. Never updated.
- Index `ix_claims_review` on (`status`, `submitted_at`, `id`) for the staff list.
- `processed_events`: remembers handled events, so a repeated one is skipped.

Tables for the admin pages:

![Tables for the admin pages](../../gcp/diagrams/26-admin-tables.svg)

- `access_changes`: one row per created user or changed access: who, whom, old, new, when. Old values are null for a new user. Only its
  status changes later; nothing deletes a row. A check refuses a change of one's own access.
- `access_ended`: staff tokens of this person count only if they signed in after `ended_at`.
- `failure_reports`: newest known state of each failed event of any service. An older report never replaces a newer one.
  `requested_action` is set while a replay or discard has no answer yet.
- `failure_history`: what happened to it, by whom and why.

**Connections.** Each service keeps a small pool. The budget for the small Cloud SQL machine is in
[GCP LLD 4.14](../../gcp/03-low-level-design.md#414-cloud-sql).

## Diagrams

![Modules inside claims-api](../../gcp/diagrams/18-claims-components.svg)

![Access check for one request](../../gcp/diagrams/21-access-check.svg)

Also in the design above: [10 create, upload and submit](#42-upload-and-submit), [12 claim states](#43-claim-states),
[13 claims database](#44-claims-database). Sources: [diagram sources](../../gcp/diagrams/README.md).
