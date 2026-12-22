# Adjudication system

Part of the [four systems](../README.md).

## Purpose

Decides each submitted claim with fixed rules, using the facts from AI pre-adjudication, and learns from a person's review.

## Services

| Service | Runs as | README |
| --- | --- | --- |
| adjudicator | Kafka worker with four consumers: groups `adjudicator` (claims) and `ai-results` (the AI's report) decide claims together, group `ai-feedback` keeps a person's feedback on the AI result, group `adjudicator-actions` replays or discards its failed events for an admin | [services/adjudicator](../../../services/adjudicator/README.md) |

Owner: Adjudication team.

## Data it owns

The `adjudication` database: `adjudications` (facts, model and prompt version behind each outcome), `assessment_feedback`,
and eventkit's `outbox`, `processed_events` and `failed_events` ([4.4](#44-adjudication-database)).

## Produces and consumes

| Direction | What | Contract |
| --- | --- | --- |
| Consumes | `claim.submitted.v1`, consumer group `adjudicator` | [schema](../../../shared/contracts/events/claim.submitted.v1.schema.json) |
| Consumes | `claim.pre-adjudicated.v1`, consumer group `ai-results` | [schema](../../../shared/contracts/events/claim.pre-adjudicated.v1.schema.json) |
| Produces | `claim.adjudicated.v1`, through the outbox | [schema](../../../shared/contracts/events/claim.adjudicated.v1.schema.json) |
| Consumes | `claim.reviewed.v1`, consumer group `ai-feedback` | [schema](../../../shared/contracts/events/claim.reviewed.v1.schema.json) |
| Produces | `failed-event.changed.v1`, for the admin page | [schema](../../../shared/contracts/events/failed-event.changed.v1.schema.json) |
| Consumes | `failed-event.action-requested.v1`, consumer group `adjudicator-actions` | [schema](../../../shared/contracts/events/failed-event.action-requested.v1.schema.json) |
| Dead letters | `claims.dead-letter.v1` | [schema](../../../shared/contracts/events/claims.dead-letter.v1.schema.json) |

## Never

- Lets the AI decide. Only the rules in [4.6](#46-adjudication-rules), or a person, decide; AI failure or doubt leads to
  `NEEDS_REVIEW`.
- Reads documents, or calls the AI.
- Writes to the `claims` database.
- Changes a saved AI result. Feedback is kept beside it.

## Settings

The one list is in the [service README](../../../services/adjudicator/README.md#settings): mainly the rule limits.

## Local and Google Cloud

- **Local:** the compose services `adjudicator` and `adjudication-migrate`, with PostgreSQL and Kafka.
- **Google Cloud (planned):** a Cloud Run worker pool with no URL, Cloud SQL and Managed Kafka
  ([GCP LLD 4.9](../../gcp/03-low-level-design.md#49-cloud-run-settings), [4.16](../../gcp/03-low-level-design.md#416-configuration-and-secrets)).

## Design

Section numbers are stable: code, specs and other documents refer to them.

### 4.4 Adjudication database

One of the two PostgreSQL databases described in [4.4 Claims database](../claims/README.md#44-claims-database); the adjudicator's user
cannot reach the `claims` database, and the other way round.

**`adjudication` database**, owned by adjudicator

![Tables of the adjudication database](../../gcp/diagrams/14-adjudication-database.svg)

`failed_events` in both databases is described in [failure handling](../../shared/04-failure-handling.md#83-tracking-failed_events).
`processed_events` and `failed_events` come from eventkit.

`adjudications` keeps the facts, model and prompt version behind each outcome, so any decision can be explained later.
Its row is made by whichever event comes first and also keeps the claim, so that the other event finds it.

### 4.6 Adjudication rules

The claim is decided when both `claim.submitted.v1` and `claim.pre-adjudicated.v1` are here, in any order. The amount to pay always comes from
the claim, never from the AI's event. A claim that is too old is rejected without waiting.

Pure functions, checked in this order. The first match decides.

![Rules in order with their outcomes](../../gcp/diagrams/16-rules.svg)

| # | Condition | Outcome | Reason code |
| --- | --- | --- | --- |
| 1 | Service date more than 180 days before submission | REJECTED | `SERVICE_DATE_TOO_OLD` |
| | *From here on the AI's report is needed* | | |
| 2 | AI pre-adjudication failed | NEEDS_REVIEW | `ASSESSMENT_UNAVAILABLE` |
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
`MIN_CONFIDENCE` (0.80) and `AUTO_APPROVAL_LIMIT_CENTS` (100000). The database and Kafka use `DATABASE_URL`, `KAFKA_BOOTSTRAP` and `KAFKA_AUTH`, as in claims-worker.

### 4.12 Human review and AI feedback

| Question | Answer |
| --- | --- |
| Where is the AI result stored? | Original: `adjudications.assessment`, with model and prompt version. It is never changed. |
| How does a person see it? | `claim.adjudicated.v1` carries a copy; claims-worker saves it in `claims.assessment`; the review endpoints return it |
| Which claims can be checked? | Every `NEEDS_REVIEW` claim must be. Claims approved or rejected automatically may be, to find AI mistakes. |
| What does the adjudicator give? | Outcome, amount, reason, and for the AI: correct, partly correct or incorrect, with the right value for each wrong field |
| How is a change tracked? | `claim_reviews` holds who, when, outcome before and after. `claim_history` gets a row too. Neither is ever updated. |
| Can it be changed again? | No. One human review per claim. |
| Where does the feedback go? | `claim.reviewed.v1` → `assessment_feedback`, next to the original AI result |
| What is it for? | Share of correct AI results per model and prompt version, and new test cases for `services/ai-pre-adjudication/evals`. Nothing is retrained automatically. |

Feedback on an amount does not recalculate the rules. The person's outcome is final.

The adjudicator service runs another consumer, group `ai-feedback`, that saves each `claim.reviewed.v1` in
`assessment_feedback` (primary key `review_id`, one row per claim, linked to `adjudications`). A repeated event is
skipped; one for an unknown claim is dead. The note to the claimant is never in the event. `database.accuracy()` is
the query below.

```sql
SELECT a.model, a.prompt_version, f.verdict, count(*)
FROM adjudications a JOIN assessment_feedback f USING (claim_id)
GROUP BY 1, 2, 3;
```

## Diagrams

![Human review and AI feedback](../../gcp/diagrams/19-human-review.svg)

Also in the design above: [14 adjudication database](#44-adjudication-database), [16 rules](#46-adjudication-rules).
The processing of one event (15) is in [Integration 4.5](../integration/README.md#45-event-processing). Sources:
[diagram sources](../../gcp/diagrams/README.md).
