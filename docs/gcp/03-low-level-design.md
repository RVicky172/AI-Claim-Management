# 4. Low-level design on Google Cloud

> **Status (2026-12-21):** target design. The services run and are tested locally; cloud resources, identities and
> deployment arrive in features 030 to 032. Nothing here has been created yet.

This document holds only what is specific to Google Cloud. How the services behave (API, states, tables, events, rules,
AI pre-adjudication, human review) is the same everywhere and lives in the [detailed design](../system/05-detailed-design.md),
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

## 4.10 Identities

One service account each, with only these roles.

| Identity | Roles |
| --- | --- |
| `sa-web` | None |
| `sa-claims-api` | Cloud SQL Client; Storage Object Creator and Viewer on the bucket; Token Creator on itself (to sign URLs); read its own secret |
| `sa-claims-worker` | Cloud SQL Client; Managed Kafka Client; read the claims secret |
| `sa-adjudicator` | Cloud SQL Client; Managed Kafka Client; Cloud Run Invoker on ai-pre-adjudication; read its own secret |
| `sa-ai-pre-adjudication` | Storage Object Viewer on the bucket; Vertex AI User |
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

## 4.13 Cloud Storage

| Aspect | Design |
| --- | --- |
| Bucket | `$PROJECT_ID-claims-documents` in `us-central1`, uniform bucket-level access, public access prevention on |
| Objects | `claims/{claim_id}/{document_id}`; never a user's file name |
| Upload | V4 signed `PUT` URL, 10 minutes, fixing `Content-Type`, `x-goog-content-length-range: n,n` and `x-goog-if-generation-match: 0` ([4.2](../system/05-detailed-design.md#42-upload-and-submit)) |
| Download | V4 signed `GET` URL, 5 minutes, for the generation saved at submit |
| Signing | claims-api signs with its own identity through the IAM `signBlob` API (Token Creator on itself). No key file exists. |
| CORS | Only the web origin; methods `PUT` and `GET`; the three upload headers allowed |
| Lifecycle | Objects older than 30 days are deleted: drafts never submitted, and all demo documents |
| Access | claims-api creates and reads; ai-pre-adjudication reads; nobody else, and no public access |

## 4.14 Cloud SQL

| Aspect | Design |
| --- | --- |
| Instance | `claims-pg`, PostgreSQL 16, Enterprise edition, `db-f1-micro`, `us-central1`, 10 GB storage |
| Databases and users | `claims` (user `claims`) and `adjudication` (user `adjudication`); each user owns only its database |
| Connection | Cloud Run mounts the instance with `--add-cloudsql-instances` (services) or `--set-cloudsql-instances` (worker pools). The socket is encrypted and IAM-checked (Cloud SQL Client role). |
| `DATABASE_URL` | `postgresql+asyncpg://USER:PASSWORD@/DATABASE?host=/cloudsql/PROJECT:us-central1:claims-pg`, stored whole as a secret (4.16) |
| Migrations | A Cloud Run job from the same image runs `alembic upgrade head` before each deployment; migrations only add |
| Cost control | Stopped between demos with `--activation-policy=NEVER` |

**Connections.** `db-f1-micro` allows about 25 in total (confirm with `SHOW max_connections`). Budget: claims-api
2 instances × 4, claims-worker 3, adjudicator 3 × 2, migrations 1. That is 18. Raising any instance limit means
redoing this sum or choosing a larger machine.

## 4.15 Managed Kafka

| Aspect | Design |
| --- | --- |
| Cluster | `claims-kafka`, 3 vCPU and 3 GiB (the minimum), `us-central1`, created for a demo and deleted the same day |
| Topics | `claim.submitted.v1`, `claim.adjudicated.v1`, `claim.reviewed.v1`, `claims.dead-letter.v1`; 3 partitions, replication factor 3 |
| Network | Reachable only inside the VPC. claims-worker and adjudicator use Direct VPC egress, `private-ranges-only`. |
| Authentication | TLS and the service's Google identity: `KAFKA_AUTH=google`, role Managed Kafka Client |
| `KAFKA_BOOTSTRAP` | The cluster's bootstrap address, shown by `gcloud managed-kafka clusters describe` |
| Deletion | Discards the messages. Claims and outcomes are safe in PostgreSQL; a claim submitted while the cluster is gone waits in the outbox. |

If Managed Kafka is not available, the [deployment guide 5.7](04-deployment-guide.md#57-if-managed-kafka-is-not-available)
describes the VM fallback; only `KAFKA_BOOTSTRAP` and `KAFKA_AUTH` change.

## 4.16 Configuration and secrets

Settings are environment variables, the same names as locally. Only the values change. claims-api refuses to start on
Cloud Run (where `K_SERVICE` is set) with an emulator setting. Secrets come from Secret Manager, each readable only by its own identity.

| Service | Values on Google Cloud | Secret |
| --- | --- | --- |
| web | `API_URL`, `STORAGE_URL` = `https://storage.googleapis.com`, `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`; `FIREBASE_EMULATOR_URL` set but empty | None; everything is public |
| claims-api | `GCP_PROJECT`, `ALLOWED_ORIGINS` = the web URL, `DOCUMENTS_BUCKET`; no `*_EMULATOR_HOST` | `DATABASE_URL` from `claims-database-url` |
| claims-worker | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google` | `DATABASE_URL` from `claims-database-url` |
| adjudicator | `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, `AI_PRE_ADJUDICATION_URL` = the ai-pre-adjudication URL, `AI_PRE_ADJUDICATION_AUTH=google` | `DATABASE_URL` from `adjudication-database-url` |
| ai-pre-adjudication | `AI_PROVIDER=gemini`, `AI_MODEL`, `GCP_PROJECT`, `DOCUMENTS_BUCKET`; no `STORAGE_EMULATOR_HOST` | None |

Every Python service also gets `GOOGLE_CLOUD_PROJECT` = the project ID. Cloud Run does not set it, and without it log
lines are not linked to their traces (4.11).

The list of settings each service accepts is in its README; this table only gives the cloud values.

## 4.17 Gemini on Vertex AI

| Aspect | Design |
| --- | --- |
| Model | `gemini-3.5-flash-lite` by configuration (`AI_MODEL`), listed until at least 2027-07-21 |
| Location | `global` |
| Access | Through Vertex AI with the ai-pre-adjudication's identity (Vertex AI User). No API key, and not the Gemini Developer API, which the trial credit does not cover. |
| Callers | Only the adjudicator's identity may invoke ai-pre-adjudication (Cloud Run Invoker); it sends a Google-signed ID token (`AI_PRE_ADJUDICATION_AUTH=google`) |
| Cost | About $0.30 per million input tokens; a demo costs cents ([HLD 3.8](02-high-level-design.md#38-cost)) |
| Before changing model or prompt | Run the sample claims against real Gemini, on purpose only |
