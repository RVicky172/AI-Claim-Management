# The four systems

The platform is four separate systems. They meet only through the contracts in
[shared/contracts](../../shared/contracts/README.md): Kafka events and the claims API.

| System | Purpose | Contains |
| --- | --- | --- |
| [Claims](claims/README.md) | Take claims and documents from people, show outcomes | web, claims-api, claims-worker |
| [Integration](integration/README.md) | Carry events between the systems; define every API and event | Kafka topics, contracts, eventkit |
| [AI pre-adjudication](ai-pre-adjudication/README.md) | Read the documents and report facts, never decide | data-uploader, ai-pre-adjudication |
| [Adjudication](adjudication/README.md) | Decide each claim with fixed rules; learn from reviews | adjudicator |

![The four systems and how they connect](../gcp/diagrams/00-systems.svg)

The numbers are those of the [connections](#connections). The path of one claim over time:
[architecture](../gcp/02-high-level-design.md#31-the-system-at-a-glance) (01), [context](../gcp/02-high-level-design.md) (02)
and [claim journey](../gcp/02-high-level-design.md) (03).

## Where each step is described

The numbered steps of the [architecture diagram](../gcp/02-high-level-design.md#31-the-system-at-a-glance), and the
section that describes each. Section numbers are stable; 4.9 to 4.11 and 4.13 onwards are in the
[GCP low-level design](../gcp/03-low-level-design.md).

| Architecture steps | Service | Described in |
| --- | --- | --- |
| 1 to 6 | web, claims-api | [4.1](claims/README.md#41-rest-api) REST API, [4.2](claims/README.md#42-upload-and-submit) upload and submit, [4.3](claims/README.md#43-claim-states) states |
| 6, 16, 19 | Databases | [4.4](claims/README.md#44-claims-database) |
| 7 to 9, 13, 15, 17 to 19 | claims-worker, data-uploader, adjudicator | [4.5](integration/README.md#45-event-processing) event processing |
| 10 to 14 | data-uploader, ai-pre-adjudication | [4.7](ai-pre-adjudication/README.md#47-ai-pre-adjudication) |
| 16 | adjudicator | [4.6](adjudication/README.md#46-adjudication-rules) rules |
| After 19 | claims-api, adjudicator | [4.12](adjudication/README.md#412-human-review-and-ai-feedback) human review |
| All | Code inside a service | [4.8](../shared/02-repository-and-teams.md#68-code-structure-inside-a-service) |

## Connections

Every way the systems talk to each other. Kafka topics and their consumer groups are created in
[`infra/local/create-topics.sh`](../../infra/local/create-topics.sh); Integration carries all of them.

| # | Connection | From | To | Contract |
| --- | --- | --- | --- | --- |
| 1 | HTTPS, REST API | Claims: web | Claims: claims-api | [claims-api.v1.yaml](../../shared/contracts/openapi/claims-api.v1.yaml) |
| 2 | Kafka `claim.submitted.v1` | Claims: claims-api, sent by claims-worker from the outbox | Adjudication: group `adjudicator`, and AI pre-adjudication: group `data-uploader`, independently | [claim.submitted.v1.schema.json](../../shared/contracts/events/claim.submitted.v1.schema.json) |
| 3 | Kafka `claim.pre-adjudicated.v1` | AI pre-adjudication: data-uploader, from its outbox | Adjudication: group `ai-results` | [claim.pre-adjudicated.v1.schema.json](../../shared/contracts/events/claim.pre-adjudicated.v1.schema.json) |
| 4 | Copy from storage | AI pre-adjudication: data-uploader | Claims: documents bucket, the exact version saved at submit | The URIs and generations in connection 2 |
| 5 | Kafka `claim.adjudicated.v1` | Adjudication, from its outbox | Claims: claims-worker, group `claims-results` | [claim.adjudicated.v1.schema.json](../../shared/contracts/events/claim.adjudicated.v1.schema.json) |
| 6 | Kafka `claim.reviewed.v1` | Claims: claims-api, sent by claims-worker from the outbox | Adjudication: group `ai-feedback` | [claim.reviewed.v1.schema.json](../../shared/contracts/events/claim.reviewed.v1.schema.json) |
| 7 | Kafka `claims.dead-letter.v1` | Any consumer, for an event it can never handle | People and alerts | [claims.dead-letter.v1.schema.json](../../shared/contracts/events/claims.dead-letter.v1.schema.json) |
| 8 | Kafka `failed-event.changed.v1` | Any service with failed events, when one is dead, replayed, solved or discarded | Claims: group `failed-event-list`, for the admin page | [failed-event.changed.v1.schema.json](../../shared/contracts/events/failed-event.changed.v1.schema.json) |
| 9 | Kafka `failed-event.action-requested.v1` | Claims: claims-api, for an admin | The service that failed: groups `claims-worker-actions`, `adjudicator-actions`, `data-uploader-actions` | [failed-event.action-requested.v1.schema.json](../../shared/contracts/events/failed-event.action-requested.v1.schema.json) |

Inside AI pre-adjudication, data-uploader calls the agent over private HTTP: `POST /v1/assessments`,
[ai-pre-adjudication.v1.yaml](../../shared/contracts/openapi/ai-pre-adjudication.v1.yaml).

Nothing else connects them: no shared database, no shared code apart from the eventkit library, and no other calls.
A new connection starts with its contract ([contract rules](../../shared/contracts/README.md#rules)).
