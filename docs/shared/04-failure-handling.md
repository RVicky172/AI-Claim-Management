# 8. Failure handling

**Goal:** one failing part never takes down the others, no claim is lost, and every failure can be found and replayed.

## 8.1 The patterns we use

| Pattern | Problem it solves | Here |
| --- | --- | --- |
| **Saga, by choreography** | One business process covers several services and databases, with no shared transaction | Each service does its step and publishes an event. A step that cannot finish leads to `NEEDS_REVIEW`, so every claim can still reach an end. |
| **Transactional outbox** | Saving data and publishing an event can half-succeed | The event is saved with the data and sent afterwards |
| **Idempotent consumer (inbox)** | Kafka may deliver an event twice | `processed_events`, or a unique claim ID, makes the second one harmless |
| **Retry with growing delay** | Short problems | Three quick attempts, then after 1, 5 and 30 minutes |
| **Dead letter + replay** | Events that keep failing | Stored, announced, repaired, replayed |
| **Circuit breaker** | Hammering a service that is down | The consumer pauses and tests again with growing delay |
| **Timeout** | Waiting for ever | Every network call has one |
| **Bulkhead** | One part using up everything | Separate services, databases, connection limits and consumer groups |

**Why not an orchestrator?** An orchestrator is a central service that calls each step and tracks progress. It is worth
having when a process has many steps that must be undone, such as booking and paying. Ours has two steps and nothing to
undo, and a central service would be one more thing whose failure stops everything. If paying the money is added later,
reconsider it; on Google Cloud that would be Workflows.

## 8.2 What happens to an event that fails

![Handling of a failing event](../gcp/diagrams/20-failure-handling.svg)

The consumer asks one question: **is it this event, or is it everything?**

| Kind | Example | Action | Other claims |
| --- | --- | --- | --- |
| **Dependency down** | Database unreachable | Pause. Try the same event again after 1, 2, 4 … 30 s. Nothing is skipped. Events wait safely in Kafka. | Wait, because they would fail too |
| **This event fails** | Unexpected error in the code for one claim | Three quick attempts, then set it aside in `failed_events` and **go on**. Tried again after 1, 5 and 30 minutes. | Not affected |
| **Event can never work** | Not valid JSON | Set aside as dead at once | Not affected |

An event that is still failing after the last delay becomes **dead**: it stays in `failed_events`, a copy goes to the
topic `claims.dead-letter.v1`, and an alert is raised.

**Order.** An event set aside is overtaken by later ones. That is safe here: each claim has one event per topic, and a
claim only changes state from the state it is expected to be in.

## 8.3 Tracking: `failed_events`

Each service has this table in its own database.

| Column | Meaning |
| --- | --- |
| `id`, `consumer_group`, `topic`, `partition`, `offset`, `message_time` | Which event, and where it came from. The last five are unique together. The time is needed because the demo cluster is deleted and created again, and then counts offsets from 0. |
| `key`, `payload`, `headers` | The original event, byte for byte |
| `error_type`, `error_message`, `attempts`, `retries` | What went wrong, how often it was tried, and how many of those were delayed retries |
| `status` | `WAITING`, `DEAD`, `RESOLVED` or `DISCARDED` |
| `next_attempt_at`, `first_failed_at`, `updated_at` | Timing |
| `handled_by`, `note` | Who replayed or discarded it, and why |

Why a table and not only a Kafka topic: a topic cannot be searched, changed or marked as solved. Why also a topic: it
gives one place to watch across all services, and leaves room for other tools.

This table is the working record. The admin page shows a copy without the content of the event, kept in the claims database (8.4).

## 8.4 Replay and discard

**On the website:** an admin opens *Failed events*. It lists the dead events of claims-worker, the adjudicator and data-uploader, newest first, with
filters for state, service and claim. Open one, read the error, repair the cause, write a note, and choose **Replay** or **Discard**. The page
then shows the result by itself.

| State on the page | Meaning |
| --- | --- |
| Open | Dead: somebody has to act |
| Replayed | A replay was requested, or the event is being tried again |
| Solved | The event was handled |
| Discarded | It is never tried again, and stays in the list |

**How it works.** No service reads another's database, so two events carry the information:

1. When an event becomes dead, is replayed, solved or discarded, its service sends `failed-event.changed.v1`, without the content. claims-worker
   keeps the newest state for the page (consumer group `failed-event-list`).
2. claims-api saves the admin's request and sends `failed-event.action-requested.v1`. The service that failed carries it out (groups `claims-worker-actions`,
   `adjudicator-actions`, `data-uploader-actions`) and reports the new state. If that service is stopped, the request waits.

A second request for the same event is refused, or has no effect. Failures of the group `failed-event-list` itself are never reported, because
that could go on for ever. Only the command shows them.

**With the command,** in the container of the service. It also shows events that still wait for an automatic retry, and can replay all at once:

```bash
python -m eventkit.failures list
python -m eventkit.failures replay ID --by NAME --note "fixed in release 12"
python -m eventkit.failures replay --all-dead --by NAME --note "..."
python -m eventkit.failures discard ID --by NAME --note "test data"
```

Replay puts the event back to `WAITING` with fresh attempts; the running service picks it up. It is safe to replay an
event that had in fact succeeded, because consumers are idempotent. What the command changes appears on the page too.

## 8.5 Can one failure spread?

| If this stops | What users notice | What happens by itself |
| --- | --- | --- |
| Kafka | Nothing on submit; outcomes come later | Events wait in the outbox |
| Adjudicator service | Outcomes come later | Events wait in Kafka |
| AI pre-adjudication or Gemini | Affected claims become *needs review* | Three attempts by data-uploader, then a person decides |
| data-uploader | New claims stay *submitted* | It continues where it stopped after its restart |
| BigQuery | Nothing for the claims; results appear there later | Rows wait in the database of data-uploader |
| claims-worker | Outcomes come later; the page *Failed events* is not up to date | Outbox and Kafka both keep their events |
| claims database | The website shows an error | Cloud Run does not restart anything; the API recovers when the database does |
| adjudication database | Outcomes come later | Consumer pauses |
| One bad event | That claim waits | Set aside; everything else continues |
| Bad release | Events are set aside | Roll back, then `replay --all-dead` |

**Each database has its own Cloud SQL instance**, so one can fail without the other. Locally both run in one container and do
fail together.

A claim could also get stuck without any error. claims-worker therefore looks for claims that have been `SUBMITTED` for
more than `STUCK_AFTER_MINUTES` (15), at start and then every `STUCK_CHECK_MINUTES` (5). Each is logged as warning
`claim_stuck` with claim ID and minutes waiting only; one check names at most 100 and then logs `claims_stuck_not_listed`
with the number of the rest. The check only reads. A failed check logs `stuck_check_failed` and tries again at the next
interval. Right after a long outage, the first check can also name claims whose outcomes are about to be saved from Kafka.

## 8.6 In production on Google Cloud

| Concern | Service and setting |
| --- | --- |
| Consumers | Cloud Run worker pools; a crashed instance is replaced automatically |
| Kafka | Managed Kafka keeps three copies of each topic in different zones; messages are kept 7 days |
| Database | Cloud SQL high availability and point-in-time recovery. **Off in the demo**, because it doubles the price. |
| Replay | The page *Failed events*, for admins. For `--all-dead`, a Cloud Run job running the commands in 8.4, limited to operators by IAM (not built yet) |
| Alerts | Cloud Monitoring, sent by email |

| Alert | When |
| --- | --- |
| Consumer lag (`managedkafka` consumer group metric) | Growing for 10 minutes |
| A dead event | Any. Log-based metric on `event_dead`. |
| Consumer paused | More than 5 minutes. Log-based metric on `consumer_paused`. |
| Oldest unsent outbox row | Older than 5 minutes |
| Stuck claim | Any |

**When an alert comes:** find the claim ID in Logs Explorer → decide whether it is one event or a dependency → fix →
replay on the page *Failed events* → check that it becomes *Solved*.

## 8.7 Requirements

| ID | Requirement | Proof |
| --- | --- | --- |
| FH-1 | One failing event delays others by less than 10 seconds | 001, integration test |
| FH-2 | No event is lost or skipped when the database or Kafka stops | 001, integration test |
| FH-3 | Every failed event can be listed, replayed and discarded, with who and why | 001, integration test; on the page 044 |
| FH-4 | Replaying a successful event changes nothing | 001 and each consumer |
| FH-5 | Stopping any one service leaves claim submission working, except claims-api and its database | 041 |
| FH-6 | Every network call has a timeout | Code review |

## Sources

[Kafka error handling patterns](https://www.confluent.io/blog/error-handling-patterns-in-kafka/) ·
[Dead letter queues](https://www.confluent.io/learn/kafka-dead-letter-queue/) ·
[Saga and choreography on Google Cloud](https://cloud.google.com/architecture/deploy-example-transactional-workflows-microservices-architecture-google-cloud) ·
[Choreography or orchestration](https://cloud.google.com/blog/topics/developers-practitioners/service-orchestration-google-cloud) ·
[Monitoring Managed Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs/monitor-cluster)
