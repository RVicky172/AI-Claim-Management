# 5. Google Cloud deployment guide

> **Status (2026-12-22):** this is the target. Cloud scripts and workflows marked † do not exist yet; the named roadmap
> feature creates them. No cloud resources have been created. Do not execute resource-changing commands without the
> user's approval.

## 5.1 Cloud environment

Cloud deployment target: Cloud Run, Managed Service for Apache Kafka, Cloud SQL, Cloud Storage, Firebase
Authentication and Gemini. The service roles and data flow are in the [HLD](02-high-level-design.md); service settings and identities
are in the [LLD](03-low-level-design.md).

For local development and testing, use the [local track](../local/README.md); it does not require Google Cloud.

## 5.2 Before you start

Complete the [account and CLI setup](01-account-and-cli-setup.md) only when roadmap Phase 3 begins. Validate the
application locally first, as described in the [local development guide](../local/01-development-and-testing.md).

## 5.3 Create the cloud resources († feature 030)

Finish the [account setup](01-account-and-cli-setup.md) first. Scripts in `infra/gcloud/` are planned for feature
030; when implemented they should be repeatable and print each command. The examples below describe the target.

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
  --set-secrets=DATABASE_URL=claims-database-url:latest \
  --min-instances=0 --max-instances=2 --concurrency=80

gcloud run worker-pools deploy adjudicator --image=$ADJUDICATOR_IMAGE --region=us-central1 \
  --service-account=sa-adjudicator@$PROJECT_ID.iam.gserviceaccount.com \
  --set-cloudsql-instances=$PROJECT_ID:us-central1:claims-pg \
  --set-secrets=DATABASE_URL=adjudication-database-url:latest \
  --network=default --subnet=default --vpc-egress=private-ranges-only --instances=1
```

`--allow-unauthenticated` on claims-api lets requests reach it; the API itself then checks the user's token. The
ai-pre-adjudication is deployed with `--no-allow-unauthenticated`.

First deployment order: ai-pre-adjudication → database migrations → claims-api → claims-worker and adjudicator → web.
Afterwards each service deploys alone.

## 5.5 CI/CD with GitHub Actions (checks: feature 002; deployment: † feature 031)

![CI/CD: pull request checks, then build, migrate, deploy with no traffic, smoke test and send traffic](diagrams/22-ci-cd.svg)

**Checks, before merging** (the first three boxes; files in `.github/workflows/`)

- One small workflow per service, one for `shared/eventkit`, and one for the repository checks, which run for every
  change. All call `check.yml`, which runs `python scripts/check.py <name>` and `docker compose build <name>`, the same
  commands as locally.
- Every workflow starts, but checks its service only if something it depends on changed: its own folder, or the shared
  folders listed in its file. Otherwise it passes at once. If it did not start at all, GitHub would wait for its result
  for ever and block the merge.
- They start for a pull request into `main` and for a push to `main`. They may only read the repository, and use no
  secret. The image is not stored.
- A rule on `main` blocks merging a pull request until all six checks pass. The repository admin may bypass it and push
  directly; the checks then run after the push.
- Measured on 2026-12-22, one run each, without stored downloads: `web` 51 s, `claims-api` 41 s, `ai-pre-adjudication`
  34 s, `adjudicator` 32 s, `eventkit` 18 s, repository checks 16 s. An unaffected project takes 5 to 10 s.
- Integration and end-to-end tests do not run here yet; feature 045 decides.

**Deployment, after merging** († feature 031)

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
the default branch.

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
