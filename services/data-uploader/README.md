# data-uploader

**Owner:** AI team · **Status:** runs locally and on Google Cloud (024)

Kafka worker that starts AI pre-adjudication as soon as a claim is submitted. It copies the documents into its own bucket, sends the whole
claim to the agent, answers with an event, and stores every result in BigQuery.

| | |
| --- | --- |
| Consumes | [claim.submitted.v1](../../shared/contracts/events/claim.submitted.v1.schema.json), consumer group `data-uploader`; [failed-event.action-requested.v1](../../shared/contracts/events/failed-event.action-requested.v1.schema.json), consumer group `data-uploader-actions` |
| Provides | [claim.pre-adjudicated.v1](../../shared/contracts/events/claim.pre-adjudicated.v1.schema.json) |
| Calls | [ai-pre-adjudication.v1.yaml](../../shared/contracts/openapi/ai-pre-adjudication.v1.yaml) |
| Data | `data_uploader` database (table `runs`), its own documents bucket, BigQuery dataset `pre_adjudication` ([tables](../../infra/bigquery/)) |
| Does not | Decide claims, call the claims API, change original documents, use the claims or adjudication database |

**System:** [AI pre-adjudication](../../docs/systems/ai-pre-adjudication/README.md). Design: 4.7 there.
[Feature 024](../../specs/features/024-event-driven-pre-adjudication/plan.md).

## One claim

1. Open a run for the claim. A repeated event finds the run and does nothing more.
2. Copy each document in exactly the version named in the event to `claims/{claim_id}/{document_id}`.
3. Send the claim and the addresses of the copies to the agent: three attempts, 45 seconds each. The claimant ID is not sent.
4. Save the result and the event `claim.pre-adjudicated.v1` in one transaction. Without a usable answer the event says `UNAVAILABLE`,
   and a person decides the claim.
5. Send the result to BigQuery. If BigQuery is away, the claim is decided anyway and the rows are sent later.

| `failure_code` | Meaning |
| --- | --- |
| `DOCUMENT_NOT_FOUND` | The version named in the event does not exist |
| Others | See the enum in the [event schema](../../shared/contracts/events/claim.pre-adjudicated.v1.schema.json) |

## Settings

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH` | As in claims-worker, with its own database |
| `AI_PRE_ADJUDICATION_URL` | Address of the agent |
| `AI_PRE_ADJUDICATION_AUTH` | `none` locally, `google` on Google Cloud. No default. |
| `GCP_PROJECT`, `BIGQUERY_DATASET` | Where the results go |
| `SOURCE_BUCKET`, `DOCUMENTS_BUCKET` | Originals (read only) and our copies. Must differ. |
| `STORAGE_EMULATOR_HOST`, `BIGQUERY_EMULATOR_URL` | Needed locally, refused on Google Cloud |
| `READY_FILE` | Exists while the service runs; the local health check looks for it |
| `READY_PORT` | Optional; opens when both consumers have their place in Kafka and the database answers |

A wrong or missing value stops the service at start, naming the setting.

## Modules

| Module | Does |
| --- | --- |
| `messages.py` | Checks the received event; builds the event to send |
| `runs.py` | One run: open, copy, ask, save |
| `copies.py` | Copies documents inside Cloud Storage, without a download |
| `pre_adjudication.py` | Asks the agent: attempts, waits, limits, token |
| `bigquery.py` | Sends finished runs to BigQuery, in batches |
| `database.py` | Table `runs` and its short transactions |
| `service.py`, `__main__.py` | Start both consumers, the relay and the export; stop cleanly |

Migrations: `alembic upgrade head` in the same image, run locally by `data-uploader-db-migrate`.

## See the results locally

```powershell
python infra/local/results.py              # the 20 newest
python infra/local/results.py CLAIM_ID     # one claim, with the steps of the agent
```

## On Google Cloud

Runs there only between up and down ([demo guide](../../docs/gcp/08-demo-guide.md)). The canonical source is the
[GCP LLD](../../docs/gcp/03-low-level-design.md) 4.9 (machine), 4.10 (identity) and 4.16 (settings).

| | |
| --- | --- |
| Runs as | Container on one virtual machine (Compute Engine) with a fixed internal address and no public one, its PostgreSQL beside it |
| Identity | `sa-data-uploader`: read the claims bucket, write its own bucket, add rows to the dataset, Managed Kafka Client, Cloud Run Invoker on ai-pre-adjudication |
| New version | GitHub stores the image; the machine gets it with the next `up` (D-049) |

## Rules

- Package `data_uploader`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- It reports facts and never decides. Rules belong to the adjudicator.
- Every event may arrive twice. No transaction is open while documents are copied or the agent works.
- Never log or send to BigQuery: claimant ID, email address, file name, description, document text.
- Check: `python scripts/check.py data-uploader` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
