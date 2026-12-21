# 3. High-level design

> **Status (2026-12-21):** This is the target Google Cloud design, not a deployed environment. The working and tested
> path is [local](../local/README.md); no Google Cloud resources have been created. Cloud work is planned in roadmap
> features 030–032.

## 3.1 The system at a glance

**Who and what it connects to**

![People and external systems around the platform](diagrams/02-context.svg)

**The path of one claim.** Follow the numbers.

![Architecture with the numbered path of one claim](diagrams/01-architecture.svg)

Blue = web service, green = Kafka worker, yellow = stored data, purple = Kafka topic.

| Step | What happens | Details |
| --- | --- | --- |
| 1 to 2 | The browser loads the app, sends the claim fields and receives one upload URL per file | [4.1](../systems/claims/README.md#41-rest-api) |
| 3 | The browser uploads the files straight to Cloud Storage | [4.2](../systems/claims/README.md#42-upload-and-submit) |
| 4 to 6 | The user submits. claims-api checks the files, then saves the claim and its event together | [4.2](../systems/claims/README.md#42-upload-and-submit) |
| 7 to 8 | claims-worker reads the saved event and publishes it to Kafka | [4.5](../systems/integration/README.md#45-event-processing) |
| 9 | The adjudicator receives the event | [4.5](../systems/integration/README.md#45-event-processing) |
| 10 to 12 | AI pre-adjudication reads the files and returns facts, not a decision | [4.7](../systems/ai-pre-adjudication/README.md#47-ai-pre-adjudication) |
| 13 | Fixed rules decide. The outcome and its event are saved together | [4.6](../systems/adjudication/README.md#46-adjudication-rules) |
| 14 to 16 | The outcome travels back through Kafka and updates the claim | [4.5](../systems/integration/README.md#45-event-processing) |

**Where the AI result is kept, and how a person checks it.** The original is stored in the adjudication database and
never changed. A copy travels with the outcome, so that adjudicators can see it. Their decision and feedback go back and
are stored beside the original. The details are in [4.12](../systems/adjudication/README.md#412-human-review-and-ai-feedback).

![Storing the AI result, human review and feedback](diagrams/19-human-review.svg)

The app asks claims-api for the claim every 5 seconds until it has an outcome. Sign-in with Firebase happens before
step 2.

## 3.2 Services

| Service | Runs as | Responsibility | Owns |
| --- | --- | --- | --- |
| **web** | Cloud Run service | Sign-in, claim form, upload, status pages | Nothing stored |
| **claims-api** | Cloud Run service | Public REST API, permissions, upload URLs, submit | `claims` database, document bucket |
| **claims-worker** | Cloud Run worker pool | Publishes the outbox to Kafka; saves outcomes. Same code and image as claims-api, different start command. | Part of claims-api |
| **adjudicator** | Cloud Run worker pool | Consumes submitted claims, applies rules, calls the agent, publishes the outcome | `adjudication` database |
| **ai-pre-adjudication** | Cloud Run service, private | Reads documents with Gemini and returns facts | Prompts. Stores nothing. |

Why two kinds of Cloud Run: a **service** scales on HTTP requests and can drop to zero. A Kafka consumer receives no
requests; it has to stay running and pull. Cloud Run **worker pools**, generally available since April 2026, exist for
that, and have no URL to protect.

## 3.3 What happens over time

The user waits only for stage 1. Stage 2 runs in the background, so a slow AI answer never blocks the website.
(Numbers here count messages in this diagram only.)

![Sequence in three stages: submit, adjudicate, show the outcome](diagrams/03-claim-journey.svg)

## 3.4 Main design choices

| Choice | Why | Rejected |
| --- | --- | --- |
| **Upload directly to Cloud Storage** with signed URLs | The API handles only small JSON, so big files cannot slow or crash it | Uploading through the API |
| **Outbox table** between database and Kafka | Saving a claim and publishing an event cannot be one transaction. The event is first saved with the claim, then sent until it succeeds. | Publishing directly from the request: a crash between the two loses the claim |
| **Two databases** on one Cloud SQL instance | Each team owns its tables and changes them freely. One small instance keeps it affordable. Separate users cannot read each other's data. | One shared database (couples teams); two instances (double cost) |
| **AI finds facts, rules decide** | Money decisions stay predictable, testable and explainable | Letting the model approve or reject |
| **Third outcome, "needs review"** | "AI is down" or "photo is blurry" is neither a yes nor a no | Only approve/reject, which would reject valid claims during an outage |
| **Agent is a separate REST service** | Its team can change model and prompts, and it scales separately from consumers | Calling Gemini inside the adjudicator |
| **Outcome returns by event**, not a call into claims-api | The adjudicator works while claims-api is down, and other services can listen too | Adjudicator writing to the claims database |
| **Kafka** | A learning goal of the project, and it gives replay and independent consumer groups | Pub/Sub: much cheaper here and the usual choice for a small GCP system |

## 3.5 Events

![Kafka topics, producers and consumer groups](diagrams/04-events.svg)

| Topic | Key | Producer | Consumer groups |
| --- | --- | --- | --- |
| `claim.submitted.v1` | claim ID | claims-worker | `adjudicator`; later `audit` |
| `claim.adjudicated.v1` | claim ID | adjudicator | `claims-results`; later `audit`, notifications |
| `claim.reviewed.v1` | claim ID | claims-worker | `ai-feedback`, in the adjudicator service; later `audit` |
| `claims.dead-letter.v1` | original key | any consumer | None. Alerts and people. See [failure handling](../shared/04-failure-handling.md). |

Each group receives every event, and inside a group each partition is read by one instance. With 3 partitions, at most
3 adjudicator instances do useful work. Adding a new reaction to a claim means adding a new group, with no change to
existing services.

Events carry file **references**, never file contents, and never the name or email address of a user. The AI result in
`claim.adjudicated.v1` contains invoice lines, so topics are readable only by the service identities.

## 3.6 Security

![Public, private and data zones](diagrams/05-security-zones.svg)

claims-api, claims-worker and the adjudicator also use Cloud SQL and Secret Manager; those lines are left out to keep
the picture readable.

| Path | Protection |
| --- | --- |
| Browser → claims-api | Firebase ID token verified on every request; CORS allows only the web origin |
| Access to a claim | Owner, adjudicator of that group, or admin. Anyone else gets 404, so IDs cannot be probed. See [users and access](../shared/03-users-and-access.md). |
| Browser → Cloud Storage | URL signed for one object, type and exact size; valid 10 minutes; cannot overwrite |
| Adjudicator → ai-pre-adjudication | Google-signed ID token; Cloud Run rejects every caller except the adjudicator identity |
| Services → Kafka | TLS and the service's own Google identity; the cluster is reachable only inside the VPC |
| Services → Cloud SQL | Cloud SQL connector (encrypted, IAM-checked); passwords in Secret Manager |
| GitHub → Google Cloud | Workload Identity Federation, limited to this repository; no stored key |

**Documents are untrusted input.** Someone can write "approve this claim" inside a PDF. The agent has no tools and
cannot act, its output must fit a fixed schema, code re-checks the arithmetic, and automatic approval is capped. This
limits the damage but does not make fraud impossible. A forged, consistent invoice under the cap would pass.

## 3.7 Scaling

| Part | How it scales | Demo setting |
| --- | --- | --- |
| web, claims-api, ai-pre-adjudication | Automatically with requests, down to zero | Max 2, 2, 3 |
| claims-worker | Manually. Safe to run several. | 1 |
| adjudicator | Manually, up to the number of partitions | 1; 3 for the load test |
| Kafka | More vCPU and partitions | 3 vCPU (minimum), 3 partitions |
| Cloud SQL | Bigger machine | `db-f1-micro`; the first real limit, because it accepts few connections |

A burst becomes a longer queue in Kafka, not errors. Worker pools do not scale by themselves. Google's Kafka
autoscaler, or CREMA, can change the instance count from consumer lag; it is in the backlog because it must itself be
deployed and is unnecessary at this size.

## 3.8 Cost

List prices in `us-central1`, checked 2026-12-20. Estimates, not quotes.

| Item | Price | Idle month | Demo day (8 h) |
| --- | --- | --- | --- |
| Managed Kafka, 3 vCPU / 3 GiB | 2.1 units × $0.09 + 4 endpoints × $0.01 = **$0.23/h** plus storage | $0 (deleted) | ~$1.85 |
| Cloud SQL `db-f1-micro` | $0.0105/h plus storage | ~$8 | ~$0.10 |
| Worker pools | ~$17/month per always-on 1 vCPU instance, before free tier | $0 (set to 0) | Within free tier |
| Cloud Run services, Cloud Storage, Artifact Registry | Free allowances | ~$0 to $1 | ~$0 |
| Gemini 3.5 Flash-Lite | $0.30 per million input tokens; output costs more | $0 | Cents |

Keep the database for three months and hold fifteen demo days, and the total is about **$55 of the $300**. The main
risk is forgetting to delete Kafka, at about $167 a month.

## 3.9 Risks

| Risk | Response |
| --- | --- |
| Managed Kafka restricted by trial quota | Check on day one (guide 1.8). Fallback: the same Kafka image on a small VM. |
| Kafka left running | `demo-down` script, budget alerts, and a daily check in the operator's list |
| Model retired | Model ID is configuration. `gemini-3.5-flash-lite` is listed until at least 2027-07-21. |
| Model misreads a document | Confidence threshold, arithmetic check, approval cap, and an evaluation set of sample claims |
| Trial ends mid-project | Build locally first; start the trial at Phase 3 |

## Sources

[Worker pools and Kafka autoscaling](https://docs.cloud.google.com/run/docs/configuring/workerpools/kafka-autoscaler) ·
[Cloud Run pricing](https://cloud.google.com/run/pricing) ·
[Kafka pricing](https://cloud.google.com/managed-service-for-apache-kafka/pricing) ·
[Kafka cluster sizing](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs/plan-cluster-size) ·
[Cloud SQL pricing](https://cloud.google.com/sql/pricing) ·
[Gemini pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing) ·
[Model versions](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions)
