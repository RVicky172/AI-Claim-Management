# Local platform

**Owner:** Platform team. Stand-ins for the Google Cloud services, started by `docker compose up --build --wait` in the
root folder. For development only.

Local setup and daily development: [local documentation](../../docs/local/README.md).

## What runs locally

| Compose service | Purpose | Google Cloud counterpart |
| --- | --- | --- |
| `web` | Claimant and staff web app | Cloud Run service |
| `claims-api` | REST API, upload URLs and claim reads/writes | Cloud Run service |
| `claims-worker` | Publishes the claims-api outbox and saves claim outcomes | Cloud Run worker pool |
| `adjudicator` | Joins submitted claims with the AI's reports, applies rules and emits outcomes | Cloud Run worker pool |
| `data-uploader` | Copies documents, asks the AI, reports the result, fills BigQuery | Container on a virtual machine (034) |
| `data-uploader-postgres`, `data-uploader-db-migrate` | Its own database and migration | Containers on the same virtual machine |
| `bigquery-emulator` | Stand-in for BigQuery: `runs`, `agent_steps`, `results` | BigQuery |
| `ai-pre-adjudication` | Returns document facts using the fake provider by default | Private Cloud Run service; Gemini is optional locally |
| `claims-db-migrate`, `adjudication-db-migrate` | One-shot database migrations | Cloud Run jobs |
| `postgres` | `claims` and `adjudication` databases | Cloud SQL for PostgreSQL |
| `kafka`, `kafka-create-topics` | Single-node Kafka and topic setup | Managed Service for Apache Kafka |
| `storage-emulator` | Local document buckets | Cloud Storage |
| `auth-emulator` | Local sign-in and token emulator | Firebase Authentication |
| `seed-local-data` | Creates the local buckets, BigQuery tables and test users | No separate cloud service |
| `kafka-ui` | Local topic and consumer inspection | Cloud console and observability tools |
| `pgadmin` | Local database viewer | Cloud SQL Studio |

## Addresses

This is the one list of local addresses; other documents link here. A test checks that every port published in
`compose.yaml` is in it. Every port is open on this machine only, and the passwords protect nothing.

| Address | What | Sign in |
| --- | --- | --- |
| http://localhost:5173 | Web app (`127.0.0.1:5173` works too, but is a separate session) | Users in `.local/users.json` |
| http://localhost:8080/docs | Claims API, OpenAPI page | Firebase token from the emulator |
| http://localhost:8090/docs | AI pre-adjudication, OpenAPI page | None locally |
| http://localhost:8085 | Kafka UI: topics, messages, consumer groups | None |
| http://localhost:8086 | pgAdmin: tables and rows of the three databases | None |
| `127.0.0.1:5432` | PostgreSQL 16: databases `claims` and `adjudication` | User = database name, password `local-only` |
| `127.0.0.1:5433` | PostgreSQL 16 of data-uploader: database `data_uploader` | User = database name, password `local-only` |
| `127.0.0.1:9050` | BigQuery stand-in, dataset `pre_adjudication`; see `python infra/local/results.py` | None |
| `127.0.0.1:9092` | Kafka (containers use `kafka:19092`) | None |
| `127.0.0.1:4443` | Cloud Storage stand-in, buckets `claims-documents` and `data-uploader-documents` | None |
| `127.0.0.1:9099` | Firebase Auth emulator, project `demo-claims` | Users in `.local/users.json` |

Five containers run once and stop, which is normal: `kafka-create-topics` creates the topics, `seed-local-data` the buckets,
the BigQuery tables and the users, and `claims-db-migrate` / `adjudication-db-migrate` / `data-uploader-db-migrate` the database tables.

pgAdmin lists three servers, `claims`, `adjudication` and `data_uploader`, each signed in as that database's own user, so it keeps the
same separation as the services. It can change rows: what you edit there skips the services' rules and events.

## Users

The first start writes [five test users](../../docs/shared/03-users-and-access.md#75-test-users) with random passwords to
`.local/users.json`. Git ignores the file. A start adds the users of the file that are missing and sets the passwords in it. It does not change roles, because
an admin may have changed them on the page *Users*.

## Data

`docker compose down` keeps databases, events, files and users. `docker compose down -v` erases them; the next start creates the users of the
file again. The sign-in stand-in saves its users when it stops: after a crash or `docker kill`, changes since its last start are lost.

## What the stand-ins do not copy

These can only be tested on Google Cloud, in features 030 and 032.

| Google Cloud | Here |
| --- | --- |
| Cloud Storage checks the signature and expiry of a signed URL | Accepts any signature |
| `x-goog-content-length-range` refuses files that are too large | Ignored |
| `x-goog-if-generation-match: 0` refuses to overwrite a file | Ignored: the file is replaced |
| A bucket has its own CORS settings | One list of allowed headers for the whole server; every website is allowed |
| Files are deleted after 30 days | Never |
| Firebase signs tokens, which expire after an hour | Tokens have no signature: expired and changed ones are accepted; the Firebase library accepts them only with `FIREBASE_AUTH_EMULATOR_HOST` set. Never set it in the cloud. |
| Firebase refuses to renew the token of an ended session | Renews it. Our own check refuses old staff tokens in both places. |
| Firebase limits sign-in attempts | No limit |
| IAM decides who may use a bucket, topic or service | No permissions |
| BigQuery drops a row sent twice within about a minute | Keeps both; the view `results` counts it once in both places |
| Kafka needs TLS and a Google token, and keeps three copies | Plain connection, one copy |
| Cloud SQL allows about 25 connections on the small machine | 100 |
