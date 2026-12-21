# 5. Deployment guide

> **Status 2026-12-20:** this is the target. Scripts and workflows marked † do not exist yet; the named feature
> creates them. Commands without † work today.

## 5.1 Environments

| | Local | Google Cloud demo |
| --- | --- | --- |
| Containers | Docker Compose | Cloud Run services and worker pools |
| Kafka | `apache/kafka` container | Managed Service for Apache Kafka |
| PostgreSQL | `postgres:16` container | Cloud SQL for PostgreSQL 16 |
| Documents | `fake-gcs-server` container | Cloud Storage |
| Sign-in | Firebase Auth emulator | Firebase Authentication |
| AI | Fake provider; real Gemini optional | Gemini |
| Settings | `.env` | Environment variables and Secret Manager |

The same images run in both. Only configuration changes.

## 5.2 Run locally

> These commands work today, but the services are only skeletons. The sample claims run in `--e2e` from feature 022.

```powershell
docker compose up --build --wait  # everything
docker compose logs -f adjudicator
python scripts/check.py --e2e     # submit the sample claims and check the outcomes
docker compose down               # stop; add -v to erase data
```

| Address | What |
| --- | --- |
| http://localhost:5173 | Web app |
| http://localhost:8080/docs | Claims API |
| http://localhost:8090/docs | AI agent |
| http://localhost:8085 | Kafka UI: topics, messages, consumer groups |

Databases, storage, test users and the differences from Google Cloud: [local platform](../infra/local/README.md).
Day-to-day work, running one service outside Docker and troubleshooting: [local development guide](09-local-development.md).

**Move to the cloud only when every sample scenario passes here.**

## 5.3 Create the cloud resources († feature 030)

Finish the [account setup](01-gcp-account-and-cli-setup.md) first. Scripts in `infra/gcloud/` can be run again safely
and print each command, so you learn what they do.

| Script | Creates |
| --- | --- |
| `01-foundation.sh` | Artifact Registry repository, service accounts, roles |
| `02-data.sh` | Cloud SQL instance, two databases and users, secrets, bucket with CORS and 30-day rule |
| `03-github.sh` | Workload Identity Federation for this repository |
| `demo-up.sh` / `demo-down.sh` | Kafka cluster, topics, worker pool instances |

The important commands inside them:

```bash
gcloud artifacts repositories create claims --repository-format=docker --location=us-central1

gcloud sql instances create claims-pg --database-version=POSTGRES_16 --edition=enterprise \
  --tier=db-f1-micro --region=us-central1 --storage-size=10

gcloud storage buckets create gs://$PROJECT_ID-claims-documents --location=us-central1 \
  --uniform-bucket-level-access --public-access-prevention
```

## 5.4 Deploy a service († feature 031)

What the pipeline does, shown for two services:

```bash
IMAGE=us-central1-docker.pkg.dev/$PROJECT_ID/claims/claims-api:$GIT_SHA
docker build -t $IMAGE services/claims-api && docker push $IMAGE

gcloud run deploy claims-api --image=$IMAGE --region=us-central1 --allow-unauthenticated \
  --service-account=sa-claims-api@$PROJECT_ID.iam.gserviceaccount.com \
  --add-cloudsql-instances=$PROJECT_ID:us-central1:claims-pg \
  --set-secrets=DB_PASSWORD=claims-db-password:latest \
  --min-instances=0 --max-instances=2 --concurrency=80

gcloud run worker-pools deploy adjudicator --image=$ADJUDICATOR_IMAGE --region=us-central1 \
  --service-account=sa-adjudicator@$PROJECT_ID.iam.gserviceaccount.com \
  --set-cloudsql-instances=$PROJECT_ID:us-central1:claims-pg \
  --set-secrets=DB_PASSWORD=adjudication-db-password:latest \
  --network=default --subnet=default --vpc-egress=private-ranges-only --instances=1
```

`--allow-unauthenticated` on claims-api lets requests reach it; the API itself then checks the user's token. The
ai-agent is deployed with `--no-allow-unauthenticated`.

First deployment order: ai-agent → database migrations → claims-api → claims-worker and adjudicator → web.
Afterwards each service deploys alone.

## 5.5 CI/CD with GitHub Actions († features 002 and 031)

```mermaid
flowchart LR
    pr[Pull request] --> changed{Which folder<br/>changed?}
    changed --> check[That service only:<br/>lint, types, unit,<br/>contract, integration]
    check --> merge[Merge to main]
    merge --> build[Build image<br/>tag = commit]
    build --> push[Artifact Registry]
    push --> mig[Cloud Run job:<br/>migrations]
    mig --> dep[Deploy with<br/>no traffic]
    dep --> smoke[Smoke test]
    smoke --> live[Send traffic]
```

- One small workflow per service, started only by changes to its folder, to `shared/contracts/`, or to `shared/eventkit/`.
  All call the same reusable workflows.
- GitHub signs in with a short-lived token through Workload Identity Federation. No key is stored.
- Worker pools have no traffic to shift. They are checked by log and consumer lag after deployment.
- Migrations only add things. Remove a column one release after the code stops using it, so rollback stays possible.

Roll back a service:

```bash
gcloud run revisions list --service=claims-api --region=us-central1
gcloud run services update-traffic claims-api --to-revisions=REVISION=100 --region=us-central1
```

**Before feature 031:** federation must trust the exact `OWNER/REPOSITORY` shown by `gh repo view`, and some repository
settings can be changed only by the owner account. A workflow's manual **Run** button appears only once its file is on
the default branch, so on this feature branch workflows start by push.

## 5.6 Demo day

```bash
bash infra/gcloud/demo-up.sh      # †  start 45 minutes ahead; Kafka takes 20 to 30
bash infra/gcloud/demo-down.sh    # †  the same day
```

| Step | Command used by `demo-up.sh` |
| --- | --- |
| Kafka | `gcloud managed-kafka clusters create claims-kafka --location=us-central1 --cpu=3 --memory=3GiB --subnets=projects/$PROJECT_ID/regions/us-central1/subnetworks/default` |
| Topics | `gcloud managed-kafka topics create claim.submitted.v1 --cluster=claims-kafka --location=us-central1 --partitions=3 --replication-factor=3` (and the other three) |
| Database on | `gcloud sql instances patch claims-pg --activation-policy=ALWAYS` |
| Workers on | `gcloud run worker-pools update adjudicator --instances=1 --region=us-central1` (and claims-worker) |

`demo-down.sh` waits until the outbox is empty and consumer lag is zero, sets workers to 0, deletes the cluster and
stops the database. Deleting Kafka discards its messages; claims and outcomes are safe in PostgreSQL. A claim
submitted while Kafka is down waits in the outbox and is processed at the next demo.

**What to show, and where**

| Show | Console page |
| --- | --- |
| Submit sample 01 in the web app | The app's URL |
| File stored under the claim ID | Cloud Storage → Buckets |
| Event and consumer groups | Managed Service for Apache Kafka → Clusters → Topics / Consumer groups |
| Services and worker pools with logs | Cloud Run |
| One claim across all services | Logging → Logs Explorer, by claim ID |
| Time spent in each step | Trace → Trace explorer |
| Both databases | Cloud SQL → Cloud SQL Studio |
| Cost so far | Billing → Reports |

Then submit sample 03 (rejected), 05 (needs review) and 07 (prompt injection). To show resilience, set the adjudicator
to 0 instances, submit claims, watch lag grow, and set it back to 1.

## 5.7 If Managed Kafka is not available

Run the same `apache/kafka` container on one small Compute Engine VM in the same VPC, with no public IP, and change
only `KAFKA_BOOTSTRAP` and the security setting. Services do not change. One VM is a single point of failure and you
maintain it yourself, which is acceptable for a demo only. Check the VM price in the
[calculator](https://cloud.google.com/products/calculator) first.

## 5.8 Load test († feature 041)

k6 in Docker, first locally, then against Cloud Run with the fake AI provider so the test measures our system and not
Gemini quota: 20 requests per second for 5 minutes, then 200 claims in one minute. Record p95 latency, instance count,
database connections, peak lag and the time to clear it, with 1 and then 3 adjudicator instances.

## 5.9 Finish the project

```powershell
gcloud projects delete $PROJECT_ID
```

This removes every resource in the project and stops all its cost.
