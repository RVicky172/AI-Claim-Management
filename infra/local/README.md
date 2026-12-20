# Local platform

**Owner:** Platform team. Stand-ins for the Google Cloud services, started by `docker compose up --build --wait` in the
root folder. For development only.

| Address | What | Sign in |
| --- | --- | --- |
| `127.0.0.1:5432` | PostgreSQL 16: databases `claims` and `adjudication` | User = database name, password `local-only` |
| `127.0.0.1:9092` | Kafka (containers use `kafka:19092`) | None |
| `127.0.0.1:4443` | Cloud Storage stand-in, bucket `claims-documents` | None |
| `127.0.0.1:9099` | Firebase Auth emulator, project `demo-claims` | Users in `.local/users.json` |
| http://localhost:8085 | Kafka UI | None |

Three containers run once and stop, which is normal: `kafka-topics` creates the topics, `setup` the bucket and the users,
and `claims-migrate` the tables.

## Users

The first start writes [five test users](../../docs/07-users-and-access.md#75-test-users) with random passwords to
`.local/users.json`. Git ignores the file. Edit it and start again to change them.

## Data

`docker compose down` keeps databases, events and files. `docker compose down -v` erases them. Users come from the file,
so they survive both.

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
| Firebase limits sign-in attempts | No limit |
| IAM decides who may use a bucket, topic or service | No permissions |
| Kafka needs TLS and a Google token, and keeps three copies | Plain connection, one copy |
| Cloud SQL allows about 25 connections on the small machine | 100 |
