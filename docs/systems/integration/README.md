# Integration

Part of the [four systems](../README.md).

## Purpose

Carries events between the systems over Kafka, and defines every API and event they share. It holds no business logic and no running service of its own.

## Services

No running service of its own. Integration is the parts every other system uses to talk:

| Part | Where | README |
| --- | --- | --- |
| Kafka topics | `kafka` container locally, Managed Kafka on Google Cloud | [Topics are created by `create-topics.sh`](../../../infra/local/create-topics.sh) |
| Contracts | `shared/contracts/` | [Contracts](../../../shared/contracts/README.md) |
| eventkit | `shared/eventkit/`, a library inside each Kafka service | [eventkit](../../../shared/eventkit/README.md) |

Owner: Platform team. The contracts have one owner each; see the [contracts table](../../../shared/contracts/README.md).

## Data it owns

- The seven topics: `claim.submitted.v1`, `claim.pre-adjudicated.v1`, `claim.adjudicated.v1`, `claim.reviewed.v1`,
  `failed-event.changed.v1`, `failed-event.action-requested.v1` and `claims.dead-letter.v1`, each with
  3 partitions and 7 days of retention.
- The shape of the eventkit tables `outbox`, `processed_events` and `failed_events`. The rows live in the database of
  the service that uses them, and belong to that service.

## Produces and consumes

Integration carries events and produces none of its own; eventkit writes `failed-event.changed.v1` in the name of the service that uses it. Who produces and who consumes each topic and API:
[connections between the four systems](../README.md#connections).

## Never

- Contains business logic. A test checks that eventkit does not.
- Lets one service read another's database, or import another's code.
- Changes a v1 contract in a way that breaks a consumer ([contract rules](../../../shared/contracts/README.md#rules)).

## Settings

eventkit reads `KAFKA_BOOTSTRAP` and `KAFKA_AUTH` (`none` locally, `google` on Google Cloud) in every service that
uses Kafka; their values are in each service README, for example [claims-api](../../../services/claims-api/README.md#settings).

## Local and Google Cloud

- **Local:** the `kafka` container, `kafka-topics` (creates the topics once) and Kafka UI on port 8085. Addresses:
  [local platform](../../../infra/local/README.md#addresses).
- **Google Cloud (planned):** Managed Service for Apache Kafka with TLS and Google sign-in
  ([GCP LLD 4.15](../../gcp/03-low-level-design.md#415-managed-kafka), [GCP HLD 3.5](../../gcp/02-high-level-design.md#35-events)).
  If it is not available on a trial: [deployment guide 5.7](../../gcp/04-deployment-guide.md#57-if-managed-kafka-is-not-available).
- What happens when an event fails, and how to replay it: [failure handling](../../shared/04-failure-handling.md).

## Design

Section numbers are stable: code, specs and other documents refer to them.

### 4.5 Event processing

#### Publishing: the outbox relay

![Outbox relay loop](../../gcp/diagrams/11-outbox.svg)

Select up to 50 unsent rows `FOR UPDATE SKIP LOCKED`, produce them with an idempotent
producer, wait for acknowledgement, set `sent_at`, commit. A crash in between sends an event twice, never zero times.

#### Consuming: data-uploader and the adjudicator

data-uploader works through [these steps](../ai-pre-adjudication/README.md#47-ai-pre-adjudication). The adjudicator joins two events:

![Adjudicator: joining the claim and the AI's report](../../gcp/diagrams/15-adjudicator-processing.svg)

For each message: validate → process → commit the database → mark the offset as finished. The client commits finished
offsets every second and at shutdown, never the offset of an event still being handled.

| Problem | Action |
| --- | --- |
| Same event again | data-uploader: the run is finished, skip. Adjudicator: the `claim_id` row already has an outcome, skip. Claims: `event_id` already in `processed_events`, skip. |
| Event cannot be parsed | Keep it in `failed_events` as dead, send a copy to `claims.dead-letter.v1`, commit the offset |
| Unexpected error for one event | Three quick attempts, then set aside, commit, continue. Tried again after 1, 5 and 30 minutes. |
| The AI's report comes before the claim, or the other way round | The adjudicator keeps the first and decides with the second. Both lock the row of the claim. |
| The agent returns 429, 5xx or times out | data-uploader makes 3 attempts, waiting about 2 s then 8 s, with jitter. Then it reports `UNAVAILABLE`, and the outcome is `NEEDS_REVIEW`. |
| The agent returns 422, or an answer in the wrong form | No retry. `UNAVAILABLE`, so `NEEDS_REVIEW`. |
| The agent returns 401, 403 or 404 | Our own setup is wrong. Pause and try the same event again, as for the database. |
| Crash after the agent answered, before the result is saved | The event is redelivered and the agent is asked again. Once saved, it is never asked again. |
| data-uploader is stopped | Claims stay `SUBMITTED`. After its restart all are worked on; nothing is lost. |
| Database unavailable | Pause and try the same event again with growing delay. Nothing is committed or skipped. |
| Shutdown signal | Stop fetching and close the consumer within 10 s. Unfinished work is redelivered. |

A message of data-uploader may take up to about 3 minutes (three 45 s calls plus waits). Meanwhile the consumer keeps contact with Kafka by
polling with its partitions paused, so Kafka does not give them to another instance.

#### Consuming: claims-worker

Group `claims-results`, topic `claim.adjudicated.v1`, dead letters to `claims.dead-letter.v1`. One transaction per event:
`processed_events` (a repeat does nothing), `SELECT status … FOR UPDATE`, then by status:

| Status | Action |
| --- | --- |
| `SUBMITTED` | `UPDATE … WHERE status = 'SUBMITTED'`: status, decision, assessment; history entry by `system` at `decided_at` |
| `NEEDS_REVIEW`, `APPROVED`, `REJECTED` | Nothing changes; warning `outcome_ignored` with the status |
| unknown claim, `DRAFT` | Only a fault sends this: the event is dead |

An event that does not fit its schema, the AI report included, is dead; the error text names fields only.

#### Failed events for the admin page

Group `failed-event-list` in claims-worker keeps the newest `failed-event.changed.v1` of each failed event. Each worker reads
`failed-event.action-requested.v1` with a group of its own, skips events of other services, and replays only what is dead. So a repeated
request does nothing. Details: [failure handling 8.4](../../shared/04-failure-handling.md#84-replay-and-discard).

The reasons behind this table, replay and alerts are in [failure handling](../../shared/04-failure-handling.md).

## Diagrams

![Kafka topics, producers and consumer groups](../../gcp/diagrams/04-events.svg)

![What happens to an event that fails](../../gcp/diagrams/20-failure-handling.svg)

Also in the design above: [11 outbox relay and 15 adjudicator processing](#45-event-processing). Sources:
[diagram sources](../../gcp/diagrams/README.md).
