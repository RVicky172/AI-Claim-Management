# 3. High-level design

> **Status (2026-12-22):** The infrastructure (Kafka, databases, bucket, secrets, identities, sign-in) was created, checked and
> deleted again on Google Cloud, and so were web, claims-api and ai-pre-adjudication. The two workers have not run there yet (features 031
> and 032). Only the free base remains; everything runs [locally](../local/README.md). Start here: which services we use and why ([3.10](#310-google-cloud-services-and-why-we-use-them)), and what
> exists between demos ([3.11](#311-up-and-down-what-exists-when)).
>
> **Feature 024** moved AI pre-adjudication into a service of its own, data-uploader. This page describes the design with it. It runs locally; on Google
> Cloud only its Terraform code exists, marked *not applied yet*. Feature 034 creates it.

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
| 9 | Two readers receive the same event: data-uploader starts to work, the adjudicator keeps the claim and waits | [4.5](../systems/integration/README.md#45-event-processing) |
| 10 to 12 | data-uploader copies the files to its own bucket and asks the agent, which reads the copies and returns facts, not a decision | [4.7](../systems/ai-pre-adjudication/README.md#47-ai-pre-adjudication) |
| 13 to 14 | data-uploader reports the facts as an event, and stores them in BigQuery. BigQuery may be late; the claim does not wait for it. | [4.7](../systems/ai-pre-adjudication/README.md#47-ai-pre-adjudication) |
| 15 to 16 | The adjudicator now has claim and report. Fixed rules decide. The outcome and its event are saved together | [4.6](../systems/adjudication/README.md#46-adjudication-rules) |
| 17 to 19 | The outcome travels back through Kafka and updates the claim | [4.5](../systems/integration/README.md#45-event-processing) |

**Where the AI result is kept, and how a person checks it.** The adjudicator stores the AI's report in its database and
never changes it. BigQuery keeps every report for later analysis. A copy travels with the outcome, so that adjudicators can see it. Their decision and feedback go back and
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
| **adjudicator** | Cloud Run worker pool | Joins the submitted claim with the AI's report, applies rules, publishes the outcome. Never calls the AI. | `adjudication` database |
| **data-uploader** (024, *not applied yet*) | Containers on a virtual machine without public address | Hears every submitted claim, copies its documents, asks the agent, reports the facts as an event, fills BigQuery | Its own PostgreSQL, the bucket with the copies, the BigQuery dataset |
| **ai-pre-adjudication** | Cloud Run service, private | The agent, a LangGraph graph: reads the copies with Gemini and returns facts | Prompts. Stores nothing. |

Why two kinds of Cloud Run: a **service** scales on HTTP requests and can drop to zero. A Kafka consumer receives no
requests; it has to stay running and pull. Cloud Run **worker pools**, generally available since April 2026, exist for
that, and have no URL to protect. data-uploader is also a Kafka reader, but the user chose a virtual machine for it: the AI side is
to be separate from the main platform, with its own database beside it (D-047, D-049).

## 3.3 What happens over time

The user waits only for stage 1. Stage 2 runs in the background, so a slow AI answer never blocks the website.
(Numbers here count messages in this diagram only.)

![Sequence in three stages: submit, read and decide, show the outcome](diagrams/03-claim-journey.svg)

## 3.4 Main design choices

| Choice | Why | Rejected |
| --- | --- | --- |
| **Upload directly to Cloud Storage** with signed URLs | The API handles only small JSON, so big files cannot slow or crash it | Uploading through the API |
| **Outbox table** between database and Kafka | Saving a claim and publishing an event cannot be one transaction. The event is first saved with the claim, then sent until it succeeds. | Publishing directly from the request: a crash between the two loses the claim |
| **Two databases**, each on its own Cloud SQL instance | Each team owns its tables and changes them freely. They do not share capacity, users or failures. They exist only during a demo, so the second one costs about a cent per hour. | One shared database (couples teams); one instance for both (needs extra SQL to separate the users) |
| **AI finds facts, rules decide** | Money decisions stay predictable, testable and explainable | Letting the model approve or reject |
| **Third outcome, "needs review"** | "AI is down" or "photo is blurry" is neither a yes nor a no | Only approve/reject, which would reject valid claims during an outage |
| **AI pre-adjudication starts with the event**, in its own consumer group (D-047) | The AI side can be changed, stopped or replaced alone. If it is away, claims wait in Kafka and nothing else stops. | The adjudicator calling the agent and waiting, as before 024 |
| **The adjudicator joins two events** | The amount to pay never passes through the AI system | Sending the claim on inside the AI's event |
| **Own copy of the documents** | After the copy the AI side needs nothing from the claims bucket, and the agent has no right on it | Reading the originals |
| **AI results in BigQuery**, sent from data-uploader's database | Usable at any later time, also after down; a failure of BigQuery delays no claim | Writing to BigQuery while the claim waits |
| **Agent is a separate REST service** | Its team can change model and prompts, and it scales separately from consumers | Calling Gemini inside data-uploader |
| **Outcome returns by event**, not a call into claims-api | The adjudicator works while claims-api is down, and other services can listen too | Adjudicator writing to the claims database |
| **Kafka** | A learning goal of the project, and it gives replay and independent consumer groups | Pub/Sub: much cheaper here and the usual choice for a small GCP system |

## 3.5 Events

![Kafka topics, producers and consumer groups](diagrams/04-events.svg)

| Topic | Key | Producer | Consumer groups |
| --- | --- | --- | --- |
| `claim.submitted.v1` | claim ID | claims-worker | `adjudicator` and, independently, `data-uploader`; later `audit` |
| `claim.pre-adjudicated.v1` | claim ID | data-uploader | `ai-results`, in the adjudicator service; later `audit` |
| `claim.adjudicated.v1` | claim ID | adjudicator | `claims-results`; later `audit`, notifications |
| `claim.reviewed.v1` | claim ID | claims-worker | `ai-feedback`, in the adjudicator service; later `audit` |
| `failed-event.changed.v1` | failure ID | every worker | `failed-event-list`, in claims-worker, for the admin page |
| `failed-event.action-requested.v1` | failure ID | claims-worker | `claims-worker-actions`, `adjudicator-actions`, `data-uploader-actions` |
| `claims.dead-letter.v1` | original key | any consumer | None. Alerts and people. See [failure handling](../shared/04-failure-handling.md). |

Each group receives every event, and inside a group each partition is read by one instance. With 3 partitions, at most
3 adjudicator instances do useful work. Adding a new reaction to a claim means adding a new group, with no change to
existing services.

Events carry file **references**, never file contents, and never the name or email address of a user. The AI results in
`claim.pre-adjudicated.v1` and `claim.adjudicated.v1` contain invoice lines, so topics are readable only by the service identities.

## 3.6 Security

![Public, private and data zones](diagrams/05-security-zones.svg)

claims-api, claims-worker and the adjudicator also use Cloud SQL and Secret Manager, and data-uploader writes the copies; those lines are left
out to keep the picture readable.

| Path | Protection |
| --- | --- |
| Browser → claims-api | Firebase ID token verified on every request; CORS allows only the web origin |
| Access to a claim | Owner, adjudicator of that group, or admin. Anyone else gets 404, so IDs cannot be probed. See [users and access](../shared/03-users-and-access.md). |
| Browser → Cloud Storage | URL signed for one object, type and exact size; valid 10 minutes; cannot overwrite |
| data-uploader → ai-pre-adjudication | Google-signed ID token; Cloud Run rejects every caller except the identity of data-uploader |
| data-uploader → claims bucket | May only read. It writes to its own bucket, and the agent may read only there. |
| data-uploader → BigQuery | May add rows, but not read, change or delete them. No claimant ID, file name or document text is stored. |
| Internet → virtual machine | No public address. Administrators reach it only through Google's tunnel, after Google has checked who they are. |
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
| data-uploader | A larger machine; one instance | 1. A claim takes seconds, so a burst waits here first. |
| Kafka | More vCPU and partitions | 3 vCPU (minimum), 3 partitions |
| Cloud SQL | Bigger machine | `db-f1-micro`; the first real limit, because it accepts few connections |

A burst becomes a longer queue in Kafka, not errors. Worker pools do not scale by themselves. Google's Kafka
autoscaler, or CREMA, can change the instance count from consumer lag; it is in the backlog because it must itself be
deployed and is unnecessary at this size.

## 3.8 Cost

List prices in `us-central1`, checked 2026-12-20; secrets, sign-in, images and logs 2026-12-22. Estimates, not quotes.

| Item | Price | Idle month | Demo day (8 h) |
| --- | --- | --- | --- |
| Managed Kafka, 3 vCPU / 3 GiB | 2.1 units × $0.09 + 4 endpoints × $0.01 = **$0.23/h** plus storage | $0 (deleted) | ~$1.85 |
| Cloud SQL, 2 × `db-f1-micro` | 2 × $0.0105/h plus storage | $0 (deleted) | ~$0.20 |
| Worker pools | ~$17/month per always-on 1 vCPU instance, before free tier | $0 (deleted) | Within free tier |
| Virtual machine of data-uploader, `e2-small`, and 2 disks of 10 GB (024, *not applied yet*) | About $0.017/h, and $0.10 per GB a month for the disks | $0 (deleted) | ~$0.16 |
| BigQuery (024, *not applied yet*) | 10 GB stored and 1 TB read a month free; adding rows about $0.01 per 200 MB | $0 | ~$0 |
| Cloud Run services, Cloud Storage | Free allowances | Under $1 | ~$0 |
| Gemini 3.5 Flash-Lite | $0.30 per million input tokens; output costs more | $0 | Cents |
| Secret Manager | 6 secret versions and 10,000 reads a month free; then $0.06 per version a month | $0 (deleted) | $0: we have 2 |
| Sign-in with email | Free up to 50,000 users a month | $0 | $0 |
| Stored images, Artifact Registry | 0.5 GiB free, then about $0.10 per GiB a month | Cents | Cents |
| Logs, metrics, traces | 50 GiB of logs and 2.5 million trace steps a month free; Google's own metrics free | $0 | $0 |
| Identities and roles (IAM) | Free | $0 | $0 |

Everything billed by the hour is deleted after each demo ([3.11](#311-up-and-down-what-exists-when)). Fifteen demo days
cost about **$30 of the $300**. The main risk is forgetting `down`: Kafka alone costs about $167 a month.

## 3.9 Risks

| Risk | Response |
| --- | --- |
| Managed Kafka refused by the trial | Did not happen: created on 2026-12-22. Fallback: the same Kafka image on a small VM. |
| The virtual machine stops | It is a single point of failure, accepted for a demo. Claims wait in Kafka for up to 7 days and are decided after its restart. |
| Kafka left running | `terraform destroy` after each demo; `status` shows what is left; budget alerts |
| Model retired | Model ID is configuration. `gemini-3.5-flash-lite` is listed until at least 2027-07-21. |
| Model misreads a document | Confidence threshold, arithmetic check, approval cap, and an evaluation set of sample claims |
| Trial ends mid-project | It runs for 90 days from sign-up. Everything was built locally first, so it is used only for Phase 3. |

## 3.10 Google Cloud services, and why we use them

![Google Cloud services grouped by purpose, each with its job and its reason](diagrams/23-cloud-services.svg)

Prices are in [3.8](#38-cost). Exact settings are in the [LLD](03-low-level-design.md). One workflow figure for each service:
[Services and workflows](07-services-and-workflows.md).

| Service | Its job here | Why this one | Rejected |
| --- | --- | --- | --- |
| **Cloud Run services** | Run web, claims-api and ai-pre-adjudication | Runs our container as it is, grows with requests, costs nothing without them | GKE: a cluster to run and pay for |
| **Cloud Run worker pools** | Run claims-worker and adjudicator | Kafka readers wait for messages, not for requests, so they must stay on. A pool has no public address. | A Cloud Run service with a minimum instance: made for requests |
| **Compute Engine** (024, *not applied yet*) | Runs data-uploader and its PostgreSQL in containers | Keeps the AI side apart from the main platform; one small machine holds service and database | A worker pool with a third Cloud SQL instance: less to maintain, but the user wanted a machine of its own (D-047, D-049) |
| **Managed Service for Apache Kafka** | Carries events between the systems | Kafka is a learning goal. Events can be read again, and each reader has its own position. Google runs the servers. | Pub/Sub: cheaper, but not Kafka. Own virtual machine: kept as fallback |
| **Cloud SQL for PostgreSQL** | Two databases: claims, adjudication | One transaction saves a claim and its event together. The same PostgreSQL 16 as locally. | Firestore: no SQL and another way of working than locally. AlloyDB: larger and dearer |
| **BigQuery** (024, *not applied yet*) | Every AI result and every step of the agent | Made for analysis with SQL; free at this size; stays after down | Another table in PostgreSQL: deleted with every down |
| **Cloud Storage** | Uploaded documents, and the copies for the AI | The browser uploads directly with a signed address; old files are deleted by a rule | Files in the database: large and slow |
| **Gemini on Vertex AI** | Reads documents and returns facts | Uses the service's own identity, so there is no API key; the trial credit covers it | Gemini Developer API and partner models: not covered |
| **Firebase Authentication** | Sign-in of claimants and staff | We never store or check a password ourselves; it has a local emulator. Terraform switches it on as Identity Platform, Google's name for the same sign-in with more settings. | Own sign-in: easy to get wrong |
| **IAM service accounts** | One identity per service | Each service gets only its own rights, and no key file can leak | One shared identity: one fault opens everything |
| **Secret Manager** | Database addresses with passwords | Readable only by the service that needs it | Plain settings: visible to everyone who sees the service |
| **Artifact Registry** | Container images | Next to Cloud Run; old versions stay for a rollback | Docker Hub: another account and sign-in |
| **Workload Identity Federation** (031) | GitHub signs in to deploy | A short-lived token in place of a stored key | A service account key in GitHub |
| **Logging, Monitoring, Trace** | Follow one claim through all services | Cloud Run sends logs there by itself | An own log system: one more thing to run |

**What these choices cost us.** Kafka is billed by the hour even when idle, and worker pools do not grow by themselves.
Both are accepted: the platform exists only during a demo, and one worker of each kind is enough for it.

## 3.11 Up and down: what exists when

![Free parts always exist; billed parts exist only between up and down](diagrams/24-up-and-down.svg)

| Moment | What exists | Cost |
| --- | --- | --- |
| After the base, before the first demo | Identities, image store, sign-in, Terraform's state | About $0 |
| Between up and down | Also Kafka, two databases, the buckets, secrets, services, workers and, from feature 034, the virtual machine of data-uploader | About $0.32 per hour (measured parts until now: $0.30) |
| After down | Only the base, with the AI's results in BigQuery (024). Claims, documents and outcomes are deleted for good. | About $0; stored images cost cents |

**Infrastructure as code.** Terraform files in the repository describe every resource. `terraform apply` compares them with
what exists, shows the difference and creates it after a `yes`; `terraform destroy` removes it again. Terraform remembers
what it created in its *state*, so it also finds the rest after a failure. `gcloud` scripts would have to do all
of that themselves (D-042).

**Why delete instead of stop.** A stopped database still costs money for its disk, and events in Kafka are lost anyway when
the cluster is deleted. Starting each demo with an empty system is cheaper and simpler than keeping half of it. The price
is a wait: Kafka has to be created again. Measured on 2026-12-22: Kafka 29 minutes, the databases 8 (created before it, in a
separate step), down 8 minutes. `up` starts 45 minutes ahead, to leave a margin. Keeping the platform running between demos is
in the [roadmap](../../specs/roadmap.md) backlog and needs its own budget (D-041).

## Sources

[Worker pools and Kafka autoscaling](https://docs.cloud.google.com/run/docs/configuring/workerpools/kafka-autoscaler) ·
[Cloud Run pricing](https://cloud.google.com/run/pricing) ·
[Kafka pricing](https://cloud.google.com/managed-service-for-apache-kafka/pricing) ·
[Kafka cluster sizing](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs/plan-cluster-size) ·
[Cloud SQL pricing](https://cloud.google.com/sql/pricing) ·
[Secret Manager pricing](https://cloud.google.com/secret-manager/pricing) ·
[Sign-in pricing](https://cloud.google.com/identity-platform/pricing) ·
[Artifact Registry pricing](https://cloud.google.com/artifact-registry/pricing) ·
[Logs, metrics and traces pricing](https://cloud.google.com/stackdriver/pricing) ·
[Gemini pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing) ·
[Model versions](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions)
