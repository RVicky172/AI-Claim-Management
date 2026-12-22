# adjudicator

**Owner:** Adjudication team · **Status:** built in feature 021; feedback on the AI in 023

Kafka consumer that decides claims. It applies rules to the claim and to the facts returned by the AI pre-adjudication service. A second
consumer keeps what a person said about the AI result, beside that result, which never changes.

| | |
| --- | --- |
| Provides | [claim.adjudicated.v1](../../shared/contracts/events/claim.adjudicated.v1.schema.json) |
| Consumes | [claim.submitted.v1](../../shared/contracts/events/claim.submitted.v1.schema.json), consumer group `adjudicator`; [claim.reviewed.v1](../../shared/contracts/events/claim.reviewed.v1.schema.json), consumer group `ai-feedback`; [ai-pre-adjudication.v1.yaml](../../shared/contracts/openapi/ai-pre-adjudication.v1.yaml) |
| Data | `adjudication` database |
| Does not | Read documents, call Gemini, write to the claims database |

**System:** [Adjudication](../../docs/systems/adjudication/README.md). Design: 4.4, 4.6 and 4.12 there, events in [Integration 4.5](../../docs/systems/integration/README.md#45-event-processing); on Google Cloud [GCP LLD](../../docs/gcp/03-low-level-design.md) 4.9 and 4.16; local run instructions are in the
[local development guide](../../docs/local/01-development-and-testing.md#95-working-on-a-python-service).
[Feature 021](../../specs/features/021-adjudicator/plan.md). Expected outcomes: [samples](../../tests/samples/README.md).

## Settings

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH` | As in claims-worker |
| `AI_PRE_ADJUDICATION_URL` | Address of the AI pre-adjudication service |
| `AI_PRE_ADJUDICATION_AUTH` | `none` locally, `google` on Google Cloud. No default. |
| `CLAIM_WINDOW_DAYS`, `MIN_CONFIDENCE`, `AUTO_APPROVAL_LIMIT_CENTS` | Limits of the rules; defaults 180, 0.80, 100000 |
| `READY_FILE` | Exists while the service runs; the local health check looks for it |
| `READY_PORT` | Optional; 8081 on Google Cloud. This port opens when both consumers have their place in Kafka and the database answers. |

A wrong or missing value stops the service at start, naming the setting.

## Modules

| Module | Does |
| --- | --- |
| `rules.py` | The nine rules, limits and fixed texts for the claimant; no input or output |
| `messages.py` | Checks the received events and the AI pre-adjudication service's answer; builds the event to send |
| `pre_adjudication.py` | Asks the AI pre-adjudication service: three attempts, waits, 45 seconds each, token |
| `adjudication.py` | One claim: open, ask, keep facts, decide |
| `feedback.py` | One `claim.reviewed.v1`: check, keep beside the AI result |
| `database.py` | Tables `adjudications` and `assessment_feedback`, their short transactions, the accuracy query |
| `service.py`, `__main__.py` | Start both consumers and the relay; stop cleanly |

How often the AI was judged right, per model and prompt version: `database.accuracy()`, the query of LLD 4.12.

Migrations: `alembic upgrade head` in the same image, run locally by `adjudication-db-migrate`.

## On Google Cloud

Target values; nothing is deployed yet (features 030 to 032). The canonical source is the [GCP LLD](../../docs/gcp/03-low-level-design.md) 4.9 (runtime), 4.10 (identity) and 4.16 (settings); change it there first.

| | |
| --- | --- |
| Runs as | Cloud Run worker pool, no URL; 1 message per instance |
| Size | 1 CPU, 512 MiB; 1 to 3 instances (at most the 3 partitions), 0 when idle |
| Network | Direct VPC egress, for Kafka |
| Identity | `sa-adjudicator`: Cloud SQL Client, Managed Kafka Client, Cloud Run Invoker on ai-pre-adjudication |
| Settings | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, `AI_PRE_ADJUDICATION_URL`, `AI_PRE_ADJUDICATION_AUTH=google`, `READY_PORT=8081`, `GOOGLE_CLOUD_PROJECT` |
| Secrets | `DATABASE_URL` from `adjudication-database-url` |

## Rules

- Package `adjudicator`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Rules are pure functions in the documented order. Test both sides of every limit.
- Commit the Kafka offset only after the result is stored. Every event may arrive twice.
- The process has no HTTP port. Locally it is healthy while the file in `READY_FILE` exists; on Google Cloud it has started when
  `READY_PORT` is open. It must stop within 10 seconds.
- Check: `python scripts/check.py adjudicator` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
