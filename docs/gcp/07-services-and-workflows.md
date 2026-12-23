# 7. Google Cloud services and their workflows

Every Google Cloud service this project uses, with one figure each: what goes in, what happens, what comes out. Why we chose each service and what
we rejected: [HLD 3.10](02-high-level-design.md#310-google-cloud-services-and-why-we-use-them). Exact settings:
[LLD](03-low-level-design.md). How to start and stop everything: [deployment guide 5.6](04-deployment-guide.md#56-demo-day).

## 7.1 All services

| # | Service | What it does here | Exists | Cost while up |
| --- | --- | --- | --- | --- |
| [7.3](#73-cloud-run-services) | Cloud Run services | Run web, claims-api and ai-pre-adjudication | Between up and down | Only while they answer |
| [7.4](#74-cloud-run-worker-pools) | Cloud Run worker pools | Run claims-worker and adjudicator | Between up and down | About $0.05/h, before the free allowance |
| [7.5](#75-cloud-run-jobs) | Cloud Run jobs | Bring database tables up to date | Between up and down | About $0 |
| [7.6](#76-compute-engine) | Compute Engine | One virtual machine for data-uploader, which listens to Kafka and triggers the AI | Between up and down | About $0.02/h |
| [7.7](#77-managed-service-for-apache-kafka) | Managed Service for Apache Kafka | Carries events between the systems | Between up and down | About $0.23/h |
| [7.8](#78-cloud-sql-for-postgresql) | Cloud SQL for PostgreSQL | Two databases: claims, adjudication | Between up and down | About $0.02/h |
| [7.9](#79-cloud-storage) | Cloud Storage | Documents and their copies; the state of Terraform | Documents until down; state always | About $0 |
| [7.10](#710-bigquery) | BigQuery | Results of the AI | Always | About $0 |
| [7.11](#711-gemini-on-vertex-ai) | Gemini on Vertex AI | Reads the documents | Nothing to create | Cents |
| [7.12](#712-firebase-authentication) | Firebase Authentication (Identity Platform) | Users, passwords and roles | Always | $0 |
| [7.13](#713-iam-service-accounts) | IAM | One identity per service, with few rights | Always | $0 |
| [7.14](#714-secret-manager) | Secret Manager | Database addresses with passwords | Between up and down | $0 |
| [7.15](#715-artifact-registry) | Artifact Registry | Container images | Always | Cents a month |
| [7.16](#716-workload-identity-federation) | Workload Identity Federation | Lets GitHub deploy without a key | Always | $0 |
| [7.17](#717-cloud-logging-monitoring-and-trace) | Cloud Logging, Monitoring, Trace | Logs, numbers and timing | Always | $0 |

Prices: [HLD 3.8](02-high-level-design.md#38-cost). Terraform creates them; it is a program on the operator's computer and not a Google Cloud service.

## 7.2 How they work together

![Architecture with the numbered path of one claim](diagrams/01-architecture.svg)

The numbers are explained in [HLD 3.1](02-high-level-design.md#31-the-system-at-a-glance). In the figures below, blue is a web service, green a worker, yellow
stored data, purple Kafka, grey a person or an identity.

## 7.3 Cloud Run services

They run our containers and start more of them when requests come. Without requests nothing runs, so the first request after a pause takes longer.

![A request from the browser through web and claims-api, and from data-uploader to the agent](diagrams/27-gcp-cloud-run-services.svg)

## 7.4 Cloud Run worker pools

Kafka readers wait for messages and not for requests, so they run all the time. They have no address on the internet.

![claims-worker and adjudicator reading and sending events](diagrams/28-gcp-worker-pools.svg)

## 7.5 Cloud Run jobs

A job runs once and ends. We have two: `claims-api-migrations` and `adjudicator-migrations`. data-uploader does the same step on its own machine.

![A migration job updates the tables before the new version starts](diagrams/29-gcp-cloud-run-jobs.svg)

## 7.6 Compute Engine

There is one virtual machine, `data-uploader-vm`, and it is only for data-uploader. Its job: listen to Kafka for submitted claims and trigger AI pre-adjudication for
each one. The AI itself does not run on this machine but on [Cloud Run](#73-cloud-run-services). The machine has no public address and reaches Google's services
through its own subnet.

![data-uploader on its virtual machine, from the claim to the facts](diagrams/30-gcp-compute-engine.svg)

## 7.7 Managed Service for Apache Kafka

An event is written once and can be read by several services, each at its own speed. If a reader is down, its events wait for up to 7 days.

![Topics with their writers and readers, from submitted to decided](diagrams/31-gcp-managed-kafka.svg)

Four more topics are not in the figure: `claim.reviewed.v1` (decisions of people), `claims.dead-letter.v1`, `failed-event.changed.v1` and
`failed-event.action-requested.v1` (failed events and the admin page). All seven: [connections](../systems/README.md#connections).

## 7.8 Cloud SQL for PostgreSQL

Each system has its own database, and no service reads the database of another. data-uploader has its own PostgreSQL on its machine instead.

![Claim and event are saved together, then the event is sent](diagrams/32-gcp-cloud-sql.svg)

## 7.9 Cloud Storage

Two private buckets hold documents. A third one, made once by hand, holds the state of Terraform: its list of what it created.

![A document from the browser to the claims bucket, then to the copies the agent reads](diagrams/33-gcp-cloud-storage.svg)

## 7.10 BigQuery

A database for analysis. It keeps the results of the AI after everything else that holds claims is deleted.

![Results of the AI from the agent to the view results](diagrams/34-gcp-bigquery.svg)

## 7.11 Gemini on Vertex AI

Google's model reads the documents. It reports facts, and the rules of the adjudicator, or a person, decide.

![The agent loads the documents, asks Gemini, checks the facts and returns them](diagrams/35-gcp-gemini.svg)

## 7.12 Firebase Authentication

Google keeps users and passwords; our code never stores one. Nobody can sign up alone: an admin creates every user. Google calls the same service
Identity Platform in its console.

![Sign-in with a token, and an admin creating a user](diagrams/36-gcp-firebase-authentication.svg)

## 7.13 IAM service accounts

Every service has its own identity. The rights of each: [LLD 4.10](03-low-level-design.md#410-identities).

![A call is allowed or refused by the rights of the identity](diagrams/37-gcp-iam.svg)

## 7.14 Secret Manager

![A database password from Terraform to the service that needs it](diagrams/38-gcp-secret-manager.svg)

## 7.15 Artifact Registry

![An image from GitHub to Cloud Run and the virtual machine](diagrams/39-gcp-artifact-registry.svg)

## 7.16 Workload Identity Federation

It replaces a stored key by a short-lived token. How to deploy: [deployment guide 5.5](04-deployment-guide.md#55-cicd-with-github-actions-checks-feature-002-deployment--feature-031).

![GitHub shows a token, acts as sa-deployer and deploys](diagrams/40-gcp-workload-identity-federation.svg)

## 7.17 Cloud Logging, Monitoring and Trace

![Logs and numbers from all services to the operator](diagrams/41-gcp-observability.svg)

The search for one claim: [LLD 4.11](03-low-level-design.md#411-observability).
