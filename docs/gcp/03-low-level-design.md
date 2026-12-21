# 4. Low-level design

> **Status (2026-12-21):** This is the target Google Cloud low-level design. Services and their behavior are implemented
> locally; cloud identities, runtime settings and deployment remain planned in features 030–032.

Exact request, response and event shapes are in [shared/contracts/](../../shared/contracts/README.md). This document covers what
happens behind them. It follows the claim in the same order as the numbered
[architecture diagram](02-high-level-design.md#31-the-system-at-a-glance).

| Architecture steps | Service | Section |
| --- | --- | --- |
| 1 to 6 | web, claims-api | [4.1](#41-rest-api) REST API, [4.2](#42-upload-and-submit) upload and submit, [4.3](#43-claim-states) states |
| 6, 13, 16 | Databases | [4.4](#44-databases) |
| 7 to 9, 14 to 16 | claims-worker, adjudicator | [4.5](#45-event-processing) event processing |
| 10 to 12 | ai-agent | [4.7](#47-ai-agent) |
| 13 | adjudicator | [4.6](#46-adjudication-rules) rules |
| After 16 | claims-api, adjudicator | [4.12](#412-human-review-and-ai-feedback) human review |
| All | Code, Cloud Run, identities, logs | [4.8](#48-code-structure-inside-a-service) to [4.11](#411-observability) |

## 4.1 REST API

Principles: nouns in paths, `/v1` prefix, JSON, RFC 9457 errors with a stable `code`, cursor pagination, and
`Idempotency-Key` where a repeat would create something.

| Method and path | Who | Success | Main errors |
| --- | --- | --- | --- |
| `POST /v1/claims` | Claimant | 201 draft + upload URLs | 409 key reused with another body, 422 |
| `GET /v1/claims` | Claimant | 200 own claims | 422 wrong cursor |
| `GET /v1/claims/{id}` | Owner | 200 | 404 |
| `POST /v1/claims/{id}/upload-urls` | Owner | 200 fresh URLs | 409 not a draft |
| `POST /v1/claims/{id}/submit` | Owner | 202 | 409 files missing, 422 file content wrong |
| `GET /v1/claims/{id}/documents/{doc}/download-url` | Owner, adjudicator, admin | 200 five-minute URL | 404, 409 not submitted |
| `GET /v1/reviews/claims` | Adjudicator (their groups), admin | 200 list | 403, 422 wrong cursor or filter |
| `GET /v1/reviews/claims/{id}` | Adjudicator (their groups), admin | 200 claim, AI result, review | 403, 404 |
| `POST /v1/reviews/claims/{id}/decision` | Adjudicator (their groups) | 200 | 403, 404, 409 not decided or already reviewed, 422 |

**Staff views** never include the caller's own claims: such a claim is 404 there, as if it did not exist. Drafts and
types outside the caller's groups are 404 too. The check is one SQL condition, `staff_may_see`, used by every staff query.

**Lists** continue after the last claim shown (`next_cursor` holds its time and ID), so new claims do not move later pages.

**Documents** open in the browser through a signed link: 5 minutes, only the version checked at submit, only after submit.

`submit` is an action rather than `PATCH status=SUBMITTED` because it checks files and starts work; clients must not
set status directly.

**Access.** A verified Firebase token gives the user ID, role and groups. Permissions, groups and the order of checks are in
[users and access](../system/03-users-and-access.md).

## 4.2 Upload and submit

![Create, upload and submit, with error cases](diagrams/10-submit.svg)

1. claims-api creates `claims/{claim_id}/{document_id}`. User file names are stored only in the database.
2. It returns a V4 signed `PUT` URL, valid for 10 minutes, that fixes three headers:
   - `Content-Type`: the declared type
   - `x-goog-content-length-range: n,n`: Cloud Storage refuses any size other than the declared `n` bytes
   - `x-goog-if-generation-match: 0`: the object can be created once and never replaced. After a wrong upload the
     claimant starts a new claim.
3. On submit the API reads each object's metadata and its first 16 bytes. It checks size, total size and file signature
   (`%PDF-`, PNG or JPEG, at the very start), then saves the object's **generation**, which is its exact version.

Signing in Cloud Run uses the service's identity through the IAM API, so no key file exists. Drafts never submitted,
and all demo documents, are deleted by a 30-day bucket rule.

## 4.3 Claim states

![Claim states](diagrams/12-claim-states.svg)

Every change is `UPDATE ... WHERE status = <expected>`. Zero rows updated means somebody else got there first, so a
late or repeated event cannot overwrite a final outcome.

## 4.4 Databases

One Cloud SQL PostgreSQL instance, two databases, two users with no access to each other's database.

**`claims` database**, owned by claims-api

![Tables of the claims database](diagrams/13-claims-database.svg)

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

**`adjudication` database**, owned by adjudicator

![Tables of the adjudication database](diagrams/14-adjudication-database.svg)

`failed_events` in both databases is described in [failure handling](../system/04-failure-handling.md#83-tracking-failed_events).
`processed_events` and `failed_events` come from eventkit.

`adjudications` keeps the facts, model and prompt version behind each outcome, so any decision can be explained later.

**Connections.** `db-f1-micro` allows about 25 in total (confirm with `SHOW max_connections`). Budget: claims-api
2 instances × 4, claims-worker 3, adjudicator 3 × 2, migrations 1. That is 18. Raising any instance limit means
redoing this sum or choosing a larger machine.

## 4.5 Event processing

### Publishing: the outbox relay

![Outbox relay loop](diagrams/11-outbox.svg)

Select up to 50 unsent rows `FOR UPDATE SKIP LOCKED`, produce them with an idempotent
producer, wait for acknowledgement, set `sent_at`, commit. A crash in between sends an event twice, never zero times.

### Consuming: the adjudicator

![Adjudicator processing of one event](diagrams/15-adjudicator-processing.svg)

For each message: validate → process → commit the database → mark the offset as finished. The client commits finished
offsets every second and at shutdown, never the offset of an event still being handled.

| Problem | Action |
| --- | --- |
| Same event again | Adjudicator: the `claim_id` row already has an outcome, skip. Claims: `event_id` already in `processed_events`, skip. |
| Event cannot be parsed | Keep it in `failed_events` as dead, send a copy to `claims.dead-letter.v1`, commit the offset |
| Unexpected error for one event | Three quick attempts, then set aside, commit, continue. Tried again after 1, 5 and 30 minutes. |
| Agent returns 429, 5xx or times out | 3 attempts, waiting about 2 s then 8 s, with jitter. Then outcome `NEEDS_REVIEW`. |
| Agent returns 422, or an answer in the wrong form | No retry. `NEEDS_REVIEW`. |
| Agent returns 401, 403 or 404 | Our own setup is wrong. Pause and try the same event again, as for the database. |
| Crash after the agent answered | The assessment was saved first, so redelivery reuses it and does not pay twice |
| Database unavailable | Pause and try the same event again with growing delay. Nothing is committed or skipped. |
| Shutdown signal | Stop fetching and close the consumer within 10 s. Unfinished work is redelivered. |

A message may take up to about 3 minutes (three 45 s calls plus waits). Meanwhile the consumer keeps contact with Kafka by
polling with its partitions paused, so Kafka does not give them to another instance.

### Consuming: claims-worker

Group `claims-results`, topic `claim.adjudicated.v1`, dead letters to `claims.dead-letter.v1`. One transaction per event:
`processed_events` (a repeat does nothing), `SELECT status … FOR UPDATE`, then by status:

| Status | Action |
| --- | --- |
| `SUBMITTED` | `UPDATE … WHERE status = 'SUBMITTED'`: status, decision, assessment; history entry by `system` at `decided_at` |
| `NEEDS_REVIEW`, `APPROVED`, `REJECTED` | Nothing changes; warning `outcome_ignored` with the status |
| unknown claim, `DRAFT` | Only a fault sends this: the event is dead |

An event that does not fit its schema, the AI report included, is dead; the error text names fields only.

The reasons behind this table, replay and alerts are in [failure handling](../system/04-failure-handling.md).

## 4.6 Adjudication rules

Pure functions, checked in this order. The first match decides.

![Rules in order with their outcomes](diagrams/16-rules.svg)

| # | Condition | Outcome | Reason code |
| --- | --- | --- | --- |
| 1 | Service date more than 180 days before submission | REJECTED | `SERVICE_DATE_TOO_OLD` |
| | *The AI agent is called here* | | |
| 2 | Agent failed | NEEDS_REVIEW | `ASSESSMENT_UNAVAILABLE` |
| 3 | Suspicious content reported | NEEDS_REVIEW | `SUSPICIOUS_CONTENT` |
| 4 | No valid invoice, or no invoice total | NEEDS_REVIEW | `NO_VALID_INVOICE` |
| 5 | Confidence below 0.80 | NEEDS_REVIEW | `LOW_CONFIDENCE` |
| 6 | Provider, date or currency differ from the claim or are missing; or line items do not add up to the total | NEEDS_REVIEW | `DETAILS_MISMATCH` |
| 7 | Claimed amount above the invoice total | REJECTED | `AMOUNT_EXCEEDS_INVOICE` |
| 8 | Claimed amount above $1,000.00 | NEEDS_REVIEW | `ABOVE_AUTO_APPROVAL_LIMIT` |
| 9 | Otherwise | APPROVED for the claimed amount | `ALL_CHECKS_PASSED` |

Provider names are compared after lower-casing and removing punctuation and extra spaces. The claimant sees fixed text
for each reason code, never text written by the model.

The three limits are settings of the adjudicator, checked at start: `CLAIM_WINDOW_DAYS` (default 180),
`MIN_CONFIDENCE` (0.80) and `AUTO_APPROVAL_LIMIT_CENTS` (100000). It reaches the AI agent at `AI_AGENT_URL`;
`AI_AGENT_AUTH` is `google` on Cloud Run (a Google-signed ID token) and `none` locally, with no default. The database and
Kafka use `DATABASE_URL`, `KAFKA_BOOTSTRAP` and `KAFKA_AUTH`, as in claims-worker.

## 4.7 AI agent

![One assessment request](diagrams/17-ai-agent.svg)

| Aspect | Design |
| --- | --- |
| Endpoint | `POST /v1/assessments`, stateless, callable only by the adjudicator's identity |
| Steps | Check that each URI is in our bucket → download the exact generation → count pages, at most 20 → one Gemini call → validate → work out cents and "valid invoice" in code → return |
| Model | `gemini-3.5-flash-lite` by configuration, `global` location, temperature 0, structured output from the schema |
| Prompt | Versioned file in the repository. States that document text is data and must not be followed as instructions. |
| Invalid model output | One retry if 10 s are left, then 503 |
| Time | At most 38 s per request: storage 8 s, one model call 25 s |
| Two different invoices | No valid invoice, so a person looks at the claim |
| Provider setting | `AI_PROVIDER=fake` returns prepared answers for the sample files, matched by SHA-256, so tests are free and repeatable. `AI_PROVIDER=gemini` is real. |
| Quality check | Run the scenarios in `tests/samples/` against real Gemini before changing a model or prompt |
| Logging | Claim ID, model, token counts, duration. Never document text. |

It is one model call with a fixed schema, so it uses the `google-genai` SDK without an agent framework. Tools such as
policy lookup would be the moment to reconsider Google's Agent Development Kit.

## 4.8 Code structure inside a service

This is claims-api: plain modules in one folder. The adjudicator has the same shape, with one consumer and no REST routes.

![Modules inside claims-api](diagrams/18-claims-components.svg)

`asyncpg` and `httpx` are asynchronous. The Kafka, Cloud Storage and Firebase libraries are not, so their calls run in
threads; for Kafka, eventkit does this. claims-worker runs the relay and the results consumer in one `TaskGroup`:
if either fails, the process exits and is restarted.

## 4.9 Cloud Run settings

| | web | claims-api | claims-worker | adjudicator | ai-agent |
| --- | --- | --- | --- | --- | --- |
| Type | service | service | worker pool | worker pool | service |
| Public | yes | yes | no URL | no URL | no, IAM only |
| CPU / memory | 1 / 256 MiB | 1 / 512 MiB | 1 / 512 MiB | 1 / 512 MiB | 1 / 1 GiB |
| Instances | 0–2 | 0–2 | 1 (0 when idle) | 1–3 (0 when idle) | 0–3 |
| Concurrency | 200 | 80 | – | 1 message per instance | 8 |
| Timeout | 10 s | 30 s | – | – | 60 s |
| VPC access | no | no | yes, for Kafka | yes, for Kafka | no |
| Start command | nginx | `python -m claims_api.main` | `python -m claims_api.worker` | `python -m adjudicator` | `python -m ai_agent.main` |

## 4.10 Identities

One service account each, with only these roles.

| Identity | Roles |
| --- | --- |
| `sa-web` | None |
| `sa-claims-api` | Cloud SQL Client; Storage Object Creator and Viewer on the bucket; Token Creator on itself (to sign URLs); read its own secret |
| `sa-claims-worker` | Cloud SQL Client; Managed Kafka Client; read the claims secret |
| `sa-adjudicator` | Cloud SQL Client; Managed Kafka Client; Cloud Run Invoker on ai-agent; read its own secret |
| `sa-ai-agent` | Storage Object Viewer on the bucket; Vertex AI User |
| `sa-deployer` | Cloud Run Developer; Artifact Registry Writer; Service Account User on the five above |

## 4.11 Observability

Services write JSON logs to stdout with `severity`, `service`, `claim_id`, `event_id` and the trace ID. The W3C
`traceparent` value travels in HTTP headers, the outbox row and Kafka headers. To follow one claim, paste this into
Logs Explorer:

```
jsonPayload.claim_id="7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f"
```

Watch: API error rate and p95 latency, consumer lag per group, age of the oldest unsent outbox row, dead-letter count,
share of `ASSESSMENT_UNAVAILABLE`, and database connections.

## 4.12 Human review and AI feedback

| Question | Answer |
| --- | --- |
| Where is the AI result stored? | Original: `adjudications.assessment`, with model and prompt version. It is never changed. |
| How does a person see it? | `claim.adjudicated.v1` carries a copy; claims-worker saves it in `claims.assessment`; the review endpoints return it |
| Which claims can be checked? | Every `NEEDS_REVIEW` claim must be. Claims approved or rejected automatically may be, to find AI mistakes. |
| What does the adjudicator give? | Outcome, amount, reason, and for the AI: correct, partly correct or incorrect, with the right value for each wrong field |
| How is a change tracked? | `claim_reviews` holds who, when, outcome before and after. `claim_history` gets a row too. Neither is ever updated. |
| Can it be changed again? | No. One human review per claim. |
| Where does the feedback go? | `claim.reviewed.v1` → `assessment_feedback`, next to the original AI result |
| What is it for? | Share of correct AI results per model and prompt version, and new test cases for `services/ai-agent/evals`. Nothing is retrained automatically. |

Feedback on an amount does not recalculate the rules. The person's outcome is final.

The adjudicator service runs a second consumer, group `ai-feedback`, that saves each `claim.reviewed.v1` in
`assessment_feedback` (primary key `review_id`, one row per claim, linked to `adjudications`). A repeated event is
skipped; one for an unknown claim is dead. The note to the claimant is never in the event. `database.accuracy()` is
the query below.

```sql
SELECT a.model, a.prompt_version, f.verdict, count(*)
FROM adjudications a JOIN assessment_feedback f USING (claim_id)
GROUP BY 1, 2, 3;
```
