# Glossary

Words with a specific meaning in this project, in alphabetical order. Each entry links to where it is explained in full.

| Term | Meaning |
| --- | --- |
| **Adjudication** | Deciding whether a claim is paid. The outcome is approved, rejected or needs review. [Requirements 2.1](01-requirements.md#21-purpose) |
| **Adjudicator (person)** | Staff member who checks claims of their groups and confirms or changes the outcome. A role, never for their own claim. [Users 7.1](03-users-and-access.md#71-roles) |
| **Adjudicator (service)** | The Kafka worker that applies the automatic rules and asks AI pre-adjudication for facts. It owns the `adjudication` database. [Adjudication 4.6](../systems/adjudication/README.md#46-adjudication-rules) |
| **AI pre-adjudication** | The service that reads a claim's documents and reports facts before the adjudicator's rules decide. It never decides. Former name: AI agent (`ai-agent`), until feature 005. [AI pre-adjudication 4.7](../systems/ai-pre-adjudication/README.md#47-ai-pre-adjudication) |
| **Assessment** | What AI pre-adjudication reports about a claim's documents: facts and a confidence, never a decision. The original is kept in `adjudications.assessment` and never changed. [AI pre-adjudication 4.7](../systems/ai-pre-adjudication/README.md#47-ai-pre-adjudication) |
| **claims-worker** | Second process of claims-api, same image: sends the outbox to Kafka, saves outcomes, reports stuck claims, keeps the list of failed events. [claims-api README](../../services/claims-api/README.md) |
| **Consumer group** | Name under which a service reads a Kafka topic. Each group receives every event; inside a group each partition goes to one instance. Groups here: `adjudicator`, `ai-results`, `ai-feedback`, `claims-results`, `data-uploader`, `failed-event-list`, and one `…-actions` per worker. [HLD 3.5](../gcp/02-high-level-design.md#35-events) |
| **Contract** | The OpenAPI or JSON Schema file that defines an API or event. Services share only contracts. [Contracts](../../shared/contracts/README.md) |
| **data-uploader** | Worker that hears of each submitted claim, copies its documents, asks AI pre-adjudication, answers with an event and fills BigQuery. [README](../../services/data-uploader/README.md) |
| **Dead letter** | An event that can never be handled: kept in `failed_events` and copied to `claims.dead-letter.v1`, so a person can repair and replay it. [Failure handling](04-failure-handling.md) |
| **Draft** | A claim created but not yet submitted. Its files can still be uploaded; nobody but the owner can see it. [Claims 4.3](../systems/claims/README.md#43-claim-states) |
| **eventkit** | Small shared library for Kafka: outbox relay, consumer, retries, dead letters, replay. No business logic. [eventkit README](../../shared/eventkit/README.md) |
| **Fake reader** | `AI_PROVIDER=fake`: knows the sample documents by SHA-256 and reports prepared facts, so tests are free and repeatable. [ai-pre-adjudication README](../../services/ai-pre-adjudication/README.md) |
| **Generation** | Cloud Storage's version number of an object. Saved at submit, so the AI reads exactly the file that was checked. [Claims 4.2](../systems/claims/README.md#42-upload-and-submit) |
| **Group** | The claim types an adjudicator works on: `MEDICAL`, `DENTAL`, `OPTICAL`. Narrows what they see; not a role. [Users 7.1](03-users-and-access.md#71-roles) |
| **Idempotent** | Doing it twice has the same effect as once: a repeated submit, event or request changes nothing more. [Failure handling 8.1](04-failure-handling.md#81-the-patterns-we-use) |
| **NEEDS_REVIEW** | Third outcome: the rules cannot safely approve or reject, for example the AI failed, was unsure or found something suspicious. A person decides. [Adjudication 4.6](../systems/adjudication/README.md#46-adjudication-rules) |
| **Outbox** | Table where an event is saved in the same transaction as the data, then sent to Kafka by a relay until it succeeds. No event is lost. [Integration 4.5](../systems/integration/README.md#45-event-processing) |
| **Reason code** | Fixed code that explains an outcome, such as `AMOUNT_EXCEEDS_INVOICE`. The claimant sees fixed text for it, never model output. [Adjudication 4.6](../systems/adjudication/README.md#46-adjudication-rules) |
| **Replay** | Sending a stored failed event through its consumer again, after the cause is fixed. [Failure handling 8.4](04-failure-handling.md#84-replay-and-discard) |
| **Signed URL** | Short-lived address that lets the browser upload or download one exact file in Cloud Storage without passing through the API. [GCP LLD 4.13](../gcp/03-low-level-design.md#413-cloud-storage) |
| **Stand-in** | Local container that copies a Google Cloud product, such as `fake-gcs-server` for Cloud Storage. [Local platform](../../infra/local/README.md#what-the-stand-ins-do-not-copy) |
| **Worker pool** | Cloud Run resource for programs without HTTP requests, such as Kafka consumers. It has no URL and does not scale by itself. [HLD 3.2](../gcp/02-high-level-design.md#32-services) |
