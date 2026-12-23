# 4. Low-level design on Google Cloud

> **Status (2026-12-22):** 4.10, 4.13 to 4.15 and 4.18 were created with Terraform and checked on Google Cloud, except the
> parts marked 031. Still a target: 4.9, 4.11, 4.16 and 4.17, which arrive when the services are deployed (features 031, 032).

This document holds only what is specific to Google Cloud. How the services behave (API, states, tables, events, rules,
AI pre-adjudication, human review) is the same everywhere and lives in the [detailed design](../systems/README.md),
sections 4.1 to 4.8 and 4.12. The products and why they were chosen are in the [HLD](02-high-level-design.md); the
commands that create them are in the [deployment guide](04-deployment-guide.md).

| Section | Covers | Local stand-in |
| --- | --- | --- |
| [4.9](#49-cloud-run-settings) | Cloud Run services and worker pools | Docker Compose containers |
| [4.10](#410-identities) | Service accounts and roles | None: no permissions |
| [4.11](#411-observability) | Logs, traces, what to watch | `docker compose logs` |
| [4.13](#413-cloud-storage) | Document bucket, signed URLs, CORS, lifecycle | `fake-gcs-server` |
| [4.14](#414-cloud-sql) | Instance, databases, users, connections | `postgres:16` |
| [4.15](#415-managed-kafka) | Cluster, topics, authentication, network | `apache/kafka` |
| [4.16](#416-configuration-and-secrets) | Settings and secrets per service | `compose.yaml` and `.local/` |
| [4.17](#417-gemini-on-vertex-ai) | Model, location, access | Fake reader |
| [4.18](#418-resources-and-their-life) | Every resource, and what creates and deletes it | `docker compose up` and `down -v` |

## 4.9 Cloud Run settings

| | web | claims-api | claims-worker | adjudicator | ai-pre-adjudication |
| --- | --- | --- | --- | --- | --- |
| Type | service | service | worker pool | worker pool | service |
| Public | yes | yes | no URL | no URL | no, IAM only |
| CPU / memory | 1 / 256 MiB | 1 / 512 MiB | 1 / 512 MiB | 1 / 512 MiB | 1 / 1 GiB |
| Instances | 0–2 | 0–2 | 1 (0 when idle) | 1–3 (0 when idle) | 0–3 |
| Concurrency | 200 | 80 | – | 1 message per instance | 8 |
| Timeout | 10 s | 30 s | – | – | 60 s |
| VPC access | no | no | yes, for Kafka | yes, for Kafka | no |
| Start command | nginx | `python -m claims_api.main` | `python -m claims_api.worker` | `python -m adjudicator` | `python -m ai_pre_adjudication.main` |
| Start check | `GET /health/live` | `GET /health/ready`, asks the database | port `READY_PORT` is open | port `READY_PORT` is open | `GET /health/live` |
| Time to pass it | 60 s: 12 tries, 5 s apart | 60 s: 12 tries, 5 s apart | 120 s: 12 tries, 10 s apart | 120 s: 12 tries, 10 s apart | 60 s: 12 tries, 5 s apart |

**data-uploader (024, *not applied yet*)** is not on Cloud Run. It runs in a container beside its PostgreSQL on one virtual machine, created only together
with Kafka:

| Aspect | Design |
| --- | --- |
| Machine | `data-uploader-vm`, `e2-small` (2 shared vCPU, 2 GiB), zone `us-central1-a`, Container-Optimized OS, Secure Boot |
| Network | Own subnet `data-uploader`, `10.20.0.0/28`, in the network of Kafka. Fixed internal address `10.20.0.10`, no public one. Private Google Access is on, so it reaches Google's services and nothing else on the internet. |
| Disks | 10 GB for the system; `data-uploader-database`, 10 GB, for PostgreSQL |
| Start | A script, run at every start: mounts the disk, fetches both images, starts PostgreSQL 16, runs `alembic upgrade head`, starts the service. No container opens a port to the network. |
| Database password | Made on the machine at its first start and kept on the disk of the database; never in Terraform or Secret Manager |
| PostgreSQL image | `mirror.gcr.io/library/postgres:16-alpine`, Google's copy, because the internet cannot be reached |
| New version | GitHub only stores the image. The next `up` replaces the machine; address and database stay. Kafka keeps the claims meanwhile. |
| Look inside | `gcloud compute ssh data-uploader-vm --tunnel-through-iap`: Google checks who you are (OS Login) |

**Start checks (031).** Cloud Run asks every new version itself, for a service at the moment when it is given requests (tried on 2026-12-22). Until the check passes, a new version of a service gets no requests; if
it does not pass in time, the deployment fails and the version before it stays. A worker has no address. It
opens `READY_PORT` (8081) inside its container only when its database has answered and Kafka has given each of its consumers a place
in its group. Without this setting no port is opened, as locally.

**A faulty worker is not stopped by Cloud Run** (tried on 2026-12-22). It restarts the new version again and again, and after 5 minutes
reports it as deployed and moves the worker to it. So `infra/deploy.py` decides: it starts the switch without waiting and watches
the conditions `Active` and `MinInstancesProvisioned` of the new version. If both are not `True` within 2 minutes, it puts the old version back. The old
worker keeps running until the new one has passed.

**Which version was good.** Do not trust `Ready`: Cloud Run says it of a faulty version too, once that is retired. A rollback looks at
`ContainerHealthy` for a service and at `MinInstancesProvisioned` for a worker.

**Migration jobs (031).** `claims-api-migrations` and `adjudicator-migrations` are Cloud Run jobs. Each uses the image, identity, secret and
database connection of its service and runs `alembic upgrade head`: 1 CPU, 512 MiB, one task, no retry, at most 5 minutes.

**Who changes what (031).** Terraform creates everything in this section with its size and settings. A deployment changes only the image
and which version receives the work ([D-044](../../specs/memory/decisions.md)), and Terraform ignores both afterwards. So `up` never puts
an older version back. It also means: if you change a size or a setting while the platform is up, `up` prepares it, but it works
only from the next deployment of that service, or after down and up.

## 4.10 Identities

One service account each, with only these roles.

| Identity | Roles |
| --- | --- |
| `sa-web` | None |
| `sa-claims-api` | Cloud SQL Client; Storage Object Creator and Viewer on the bucket; Token Creator on itself (to sign URLs); read its own secret; our own role `claimsUserAdmin`, below (044, *not applied yet*) |
| `sa-claims-worker` | Cloud SQL Client; Managed Kafka Client; read the claims secret |
| `sa-adjudicator` | Cloud SQL Client; Managed Kafka Client; read its own secret. Until 024 also Cloud Run Invoker on ai-pre-adjudication |
| `sa-ai-pre-adjudication` | Storage Object Viewer on the bucket with the copies (024), no longer on the claims bucket; Vertex AI User |
| `sa-data-uploader` (024, *not applied yet*) | Storage Object Viewer on the claims bucket; Storage Object Creator and Viewer on its own; our own role `claimsRowWriter` on the BigQuery dataset: add rows, without reading or deleting them; Managed Kafka Client; Logs Writer; Artifact Registry Reader on `claims`; Cloud Run Invoker on ai-pre-adjudication |
| `sa-deployer` (031) | Our own role `claimsDeployer`, below; Artifact Registry Writer on the image store `claims` only; Service Account User on the five Cloud Run identities above, not on `sa-data-uploader`; Google requires it for deploying |

Google creates a default
service account for Compute Engine; it has no role on the project, and we do not use it.

**The role `claimsUserAdmin` (044, *not applied yet*).** For the page *Users*, claims-api may list, create and change users and end their
sessions: `firebaseauth.users.get`, `.create`, `.update`. It cannot delete users or change the settings of sign-in. Google cannot limit this to our
admin endpoints, and claims-api is public. So only `firebase.py` uses the right, only for callers who are admin in Firebase at that moment, and every
change is recorded. An attacker who takes over claims-api completely could still change users (D-053). Whether these three rights are enough is tried
in 034.

**The role `claimsDeployer` (031).** Google's ready-made role *Cloud Run Developer* can also create and delete services and open a shell in
a running container. GitHub needs none of that, so it gets only these rights (D-045):

| Rights | Needed to |
| --- | --- |
| `run.services.get`, `.list`, `.update` | See whether the platform is up; deploy a service; move its traffic |
| `run.workerpools.get`, `.list`, `.update` | The same for a worker |
| `run.jobs.get`, `.list`, `.update`, `.run` | Give a migration job the new image and run it |
| `run.revisions.get`, `.list` | See which version is ready, and which one was before it |
| `run.executions.get`, `run.operations.get` | Wait for a job or a change, and read its result |

It cannot create or delete anything in Cloud Run, change rights, create keys, or read secrets, documents, databases or logs. One risk
remains: whoever can deploy an image can make it use the rights of that service, its secret included. That is why only `main`
may sign in.

**Who may act as `sa-deployer` (031).** Only GitHub, through Workload Identity Federation, with a token valid for at most 1 hour and
no key. Google accepts the sign-in only if all four match: the **number** of the repository, the **number** of its owner,
`refs/heads/main`, and the event, which must be a push or the manual button. Names can be taken over after renaming; numbers
cannot. A pull request, another branch or a fork is refused. The event matters because GitHub's `pull_request_target` runs for a
pull request and still reports `refs/heads/main`.

## 4.11 Observability

Services write JSON logs to stdout with `severity`, `service`, `claim_id`, `event_id` and the trace ID. The W3C
`traceparent` value travels in HTTP headers, the outbox row and Kafka headers. To follow one claim, paste this into
Logs Explorer:

```
jsonPayload.claim_id="7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f"
```

Watch: API error rate and p95 latency, consumer lag per group, age of the oldest unsent outbox row, dead-letter count,
share of `ASSESSMENT_UNAVAILABLE`, and database connections.

## 4.13 Cloud Storage

| Aspect | Design |
| --- | --- |
| Bucket | `$PROJECT_ID-claims-documents` in `us-central1`, uniform bucket-level access, public access prevention on |
| Objects | `claims/{claim_id}/{document_id}`; never a user's file name |
| Upload | V4 signed `PUT` URL, 10 minutes, fixing `Content-Type`, `x-goog-content-length-range: n,n` and `x-goog-if-generation-match: 0` ([4.2](../systems/claims/README.md#42-upload-and-submit)) |
| Download | V4 signed `GET` URL, 5 minutes, for the generation saved at submit |
| Signing | claims-api signs with its own identity through the IAM `signBlob` API (Token Creator on itself). No key file exists. |
| CORS | Only the web origin; methods `PUT` and `GET`; the three upload headers allowed |
| Lifecycle | Objects older than 30 days are deleted: drafts never submitted, and all demo documents |
| Access | claims-api creates and reads; data-uploader reads (024, *not applied yet*; until then ai-pre-adjudication); no other service, and no public access. Google adds the owners of the project. |
| Copies (024, *not applied yet*) | `$PROJECT_ID-data-uploader-documents`: the same names, protection and 30 days, without CORS. data-uploader creates and reads, ai-pre-adjudication reads. |

## 4.14 Cloud SQL

| Aspect | Design |
| --- | --- |
| Instances | `claims-pg` and `adjudication-pg`, each PostgreSQL 16, Enterprise edition, `db-f1-micro`, `us-central1`, 10 GB storage |
| Databases and users | `claims` (user `claims`) on the first, `adjudication` (user `adjudication`) on the second. A user exists only on its own instance. |
| Connection | Cloud Run mounts the instance with `--add-cloudsql-instances` (services) or `--set-cloudsql-instances` (worker pools). The socket is encrypted and IAM-checked (Cloud SQL Client role). |
| `DATABASE_URL` | `postgresql+asyncpg://USER:PASSWORD@/DATABASE?host=/cloudsql/PROJECT:us-central1:INSTANCE`, stored whole as a secret (4.16) |
| Network | A public address, but no network is allowed to use it. Only the Cloud SQL connector gets in, after checking the identity. Encrypted only. |
| Migrations | A Cloud Run job from the same image runs `alembic upgrade head` before each deployment; migrations only add |
| Life | Created by up, deleted by down with all data; no backup is kept ([4.18](#418-resources-and-their-life)) |

**Connections.** `db-f1-micro` allows about 25 per instance (confirmed on 2026-12-22). Budget: claims-api
2 instances × 4, claims-worker 3 and migrations 1 make 12 on `claims-pg`; adjudicator 3 × 2 and migrations 1 make 7 on
`adjudication-pg`. During a deployment the old and one new instance run side by side for a short time: 7 more on `claims-pg`, 2 more on
`adjudication-pg`, still within the limit. The admin pages (044) added consumers but no connections. Raising any instance limit means redoing this sum or choosing a larger machine.

## 4.15 Managed Kafka

New to Kafka, or creating it for the first time? See the [Kafka guide](05-kafka-guide.md).

| Aspect | Design |
| --- | --- |
| Cluster | `claims-kafka`, 3 vCPU and 3 GiB (the minimum), `us-central1`, created for a demo and deleted the same day |
| Topics | `claim.submitted.v1`, `claim.pre-adjudicated.v1` (024, *not applied yet*), `claim.adjudicated.v1`, `claim.reviewed.v1`, `failed-event.changed.v1` and `failed-event.action-requested.v1` (044, *not applied yet*), `claims.dead-letter.v1`; 3 partitions, replication factor 3 |
| Network | Reachable only inside the VPC. claims-worker and adjudicator use Direct VPC egress, `private-ranges-only`; data-uploader is on a subnet of the same network. |
| Authentication | TLS and the service's Google identity: `KAFKA_AUTH=google`, role Managed Kafka Client |
| `KAFKA_BOOTSTRAP` | The cluster's bootstrap address with port 9092: `terraform -chdir=infra/terraform/demo output kafka_bootstrap` |
| Deletion | Down deletes the cluster at once, unread events included. The databases go with it, so no claim is left half done. While the platform is up, a Kafka failure loses nothing: events wait in the outbox. |

If Managed Kafka is not available, the [deployment guide 5.7](04-deployment-guide.md#57-if-managed-kafka-is-not-available)
describes the VM fallback; only `KAFKA_BOOTSTRAP` and `KAFKA_AUTH` change.

## 4.16 Configuration and secrets

Settings are environment variables, the same names as locally. Only the values change. claims-api refuses to start on
Cloud Run (where `K_SERVICE` is set) with an emulator setting. Secrets come from Secret Manager, each readable only by its own identity.

| Service | Values on Google Cloud | Secret |
| --- | --- | --- |
| web | `API_URL`, `STORAGE_URL` = `https://storage.googleapis.com`, `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`; `FIREBASE_EMULATOR_URL` set but empty | None; everything is public |
| claims-api | `GCP_PROJECT`, `ALLOWED_ORIGINS` = the web URL, `DOCUMENTS_BUCKET`; no `*_EMULATOR_HOST` | `DATABASE_URL` from `claims-database-url` |
| claims-worker | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, `READY_PORT=8081` (031) | `DATABASE_URL` from `claims-database-url` |
| adjudicator | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, `READY_PORT=8081` (031) | `DATABASE_URL` from `adjudication-database-url` |
| data-uploader (024, *not applied yet*) | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, `AI_PRE_ADJUDICATION_URL` = the ai-pre-adjudication URL, `AI_PRE_ADJUDICATION_AUTH=google`, `GCP_PROJECT`, `SOURCE_BUCKET`, `DOCUMENTS_BUCKET`, `BIGQUERY_DATASET=pre_adjudication`; no `*_EMULATOR_*` | None: `DATABASE_URL` is made on the machine (4.9) |
| ai-pre-adjudication | `AI_PROVIDER=gemini` (`fake` with the Terraform variable `ai_provider`), `AI_MODEL`, `GCP_PROJECT`, `DOCUMENTS_BUCKET` = the bucket with the copies (024); no `STORAGE_EMULATOR_HOST` | None |

Every Python service also gets `GOOGLE_CLOUD_PROJECT` = the project ID. Cloud Run does not set it, and without it log
lines are not linked to their traces (4.11).

The list of settings each service accepts is in its README; this table only gives the cloud values.

## 4.17 Gemini on Vertex AI

| Aspect | Design |
| --- | --- |
| Model | `gemini-3.5-flash-lite` by configuration (`AI_MODEL`), listed until at least 2027-07-21 |
| Location | `global` |
| Access | Through Vertex AI with the ai-pre-adjudication's identity (Vertex AI User). No API key, and not the Gemini Developer API, which the trial credit does not cover. |
| Callers | Only data-uploader's identity (024, *not applied yet*; until then the adjudicator's) may invoke ai-pre-adjudication (Cloud Run Invoker); it sends a Google-signed ID token (`AI_PRE_ADJUDICATION_AUTH=google`) |
| Cost | About $0.30 per million input tokens; a demo costs cents ([HLD 3.8](02-high-level-design.md#38-cost)) |
| Before changing model or prompt | Run the sample claims against real Gemini, on purpose only |

## 4.18 Resources and their life

Terraform code in two folders, each with its own state. Written in feature 030 and applied for the first time on 2026-12-22. The reasons are in
[HLD 3.11](02-high-level-design.md#311-up-and-down-what-exists-when). *Not applied yet* means that only the code exists.

**`infra/terraform/base`: applied once and kept**

| Resource | Name | Settings | Terraform type |
| --- | --- | --- | --- |
| Google Cloud APIs | The list in [setup guide 1.6](01-account-and-cli-setup.md#16-enable-the-apis) | Stay on | `google_project_service` |
| Service accounts | `sa-web`, `sa-claims-api`, `sa-claims-worker`, `sa-adjudicator`, `sa-ai-pre-adjudication`; `sa-data-uploader` (024, *not applied yet*) | [4.10](#410-identities) | `google_service_account` |
| Roles on the project | Cloud SQL Client, Managed Kafka Client, Vertex AI User | [4.10](#410-identities) | `google_project_iam_member` |
| Role on itself | Token Creator for `sa-claims-api`, to sign URLs | [4.10](#410-identities) | `google_service_account_iam_member` |
| Right to manage users (044, *not applied yet*) | `claimsUserAdmin` for `sa-claims-api` | [4.10](#410-identities) | `google_project_iam_custom_role`, `google_project_iam_member` |
| Image store | `claims` | Docker format, `us-central1` | `google_artifact_registry_repository` |
| Results of the AI (024, *not applied yet*) | Dataset `pre_adjudication` | `us-central1`. Stays after down, with all results (D-049). Terraform refuses to delete it while it holds tables. | `google_bigquery_dataset` |
| Its tables (024, *not applied yet*) | `runs`, `agent_steps`; view `results` | Schemas in `infra/bigquery`; one part per day, sorted by claim; protected from deletion | `google_bigquery_table` |
| Right to add rows (024, *not applied yet*) | `claimsRowWriter` for `sa-data-uploader` | [4.10](#410-identities) | `google_project_iam_custom_role`, `google_bigquery_dataset_iam_member` |
| Right to fetch images (024, *not applied yet*) | `sa-data-uploader` on `claims` | [4.10](#410-identities) | `google_artifact_registry_repository_iam_member` |
| Sign-in | Settings of the project | Email and password; phone and own registration off | `google_identity_platform_config` |
| Clean-up of images (031) | Rule of `claims` | Keeps the newest 5 images of each service, deletes older ones | Part of `google_artifact_registry_repository` |
| Sign-in for GitHub (031) | Pool and provider `github` | The condition in [4.10](#410-identities) | `google_iam_workload_identity_pool`, `google_iam_workload_identity_pool_provider` |
| Identity for GitHub (031) | `sa-deployer` | [4.10](#410-identities) | `google_service_account` |
| Role for GitHub (031) | `claimsDeployer` | [4.10](#410-identities) | `google_project_iam_custom_role`, `google_project_iam_member` |
| Rights around `sa-deployer` (031) | Write to `claims`; act as the five Cloud Run services; GitHub acts as it | [4.10](#410-identities) | `google_artifact_registry_repository_iam_member`, `google_service_account_iam_member` |

**`infra/terraform/demo`: applied before a demo, destroyed after it**

| Resource | Name | Settings | Terraform type |
| --- | --- | --- | --- |
| Kafka cluster | `claims-kafka` | [4.15](#415-managed-kafka) | `google_managed_kafka_cluster` |
| Topics | The seven in 4.15 | 3 partitions, 3 copies, 7 days | `google_managed_kafka_topic` |
| Database instances | `claims-pg`, `adjudication-pg` | [4.14](#414-cloud-sql); no backups, no deletion protection | `google_sql_database_instance` |
| Databases | `claims`, `adjudication` | One per instance | `google_sql_database` |
| Database users | `claims`, `adjudication` | New random password for every up | `google_sql_user` |
| Secrets | `claims-database-url`, `adjudication-database-url` | [4.16](#416-configuration-and-secrets) | `google_secret_manager_secret`, `google_secret_manager_secret_version` |
| Right to read a secret | Only the identities in 4.10 | Per secret | `google_secret_manager_secret_iam_member` |
| Buckets | `$PROJECT_ID-claims-documents`; `$PROJECT_ID-data-uploader-documents` (024, *not applied yet*) | [4.13](#413-cloud-storage); deleted with its files, soft delete off | `google_storage_bucket` |
| Rights on the bucket | Only the identities in 4.10 | Per bucket | `google_storage_bucket_iam_member` |
| Services (031) | `web`, `claims-api`, `ai-pre-adjudication` | [4.9](#49-cloud-run-settings), [4.16](#416-configuration-and-secrets) | `google_cloud_run_v2_service` |
| Right to call a service (031) | Everybody for web and claims-api; only `sa-data-uploader` for ai-pre-adjudication | Per service | `google_cloud_run_v2_service_iam_member` |
| Worker pools (031) | `claims-worker`, `adjudicator` | [4.9](#49-cloud-run-settings); only together with Kafka | `google_cloud_run_v2_worker_pool` |
| Migration jobs (031) | `claims-api-migrations`, `adjudicator-migrations` | [4.9](#49-cloud-run-settings); run once before the services are created | `google_cloud_run_v2_job` |
| Subnet (024, *not applied yet*) | `data-uploader` | [4.9](#49-cloud-run-settings) | `google_compute_subnetwork` |
| Fixed internal address (024, *not applied yet*) | `data-uploader` | [4.9](#49-cloud-run-settings) | `google_compute_address` |
| Disk of the database (024, *not applied yet*) | `data-uploader-database` | Survives a replaced machine, not down | `google_compute_disk` |
| Virtual machine (024, *not applied yet*) | `data-uploader-vm` | [4.9](#49-cloud-run-settings); only together with Kafka | `google_compute_instance` |

**State.** Terraform's list of what it created is kept in a private bucket, `$PROJECT_ID-terraform-state`, with old versions. It
is made once by hand, because Terraform needs it before it can start. It must never be deleted while a demo is up:
Terraform would forget what it has to remove. `status` would still show it.

**Passwords** are random, made anew for every up, and written with Terraform's *write-only* arguments, so they are in
neither the state nor the plan. They exist only in Secret Manager and in the database.

**The web address is known in advance:** `https://web-PROJECT_NUMBER.us-central1.run.app`. The bucket's CORS rule uses it
before the web service exists.

**`python infra/status.py`** asks Google Cloud directly, not the state, what is running. So it also finds forgotten parts.
