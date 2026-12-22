# 024 — Event-Driven AI Pre-Adjudication · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

```
claims-api ─► outbox ─► claim.submitted.v1 ─┬─► adjudicator (group adjudicator): keeps the claim
                                            └─► data-uploader (group data-uploader), on the virtual machine
                                                  1 copy documents: claims bucket ─► own bucket
                                                  2 ask ai-pre-adjudication (LangGraph, Cloud Run)
                                                  3 one transaction: result + event in the outbox
                                                  4 later: rows to BigQuery
adjudicator (group ai-results) ◄─ claim.pre-adjudicated.v1 ◄─┘
     └─► rules ─► claim.adjudicated.v1 ─► claims-worker ─► claims database, as today
```

**§1 Contracts first.** New event `claim.pre-adjudicated.v1`, below. `ai-pre-adjudication.v1.yaml` gets the optional request field `claim`
(the claimed values) and the optional answer fields `comparison` and `trace`: compatible changes. Nothing else changes in `shared/contracts/`.

**§2 New service `services/data-uploader`.** It belongs to the system AI pre-adjudication and uses eventkit like the other workers: consumer,
outbox relay, `Ready`. For each event:

1. *Open:* add a row to `runs`, or find it. A finished run ends here, so a repeated event does nothing.
2. *Copy:* look for the target; if it is missing, copy the exact source version inside Cloud Storage, without a download. Both buckets are read with
   the worker's identity. Missing source: `UNAVAILABLE` with `DOCUMENT_NOT_FOUND`. Storage down: `DependencyUnavailable`, the consumer waits.
3. *Ask:* the client `pre_adjudication.py` moves here from the adjudicator, with its three attempts, limits and Google token.
4. *Finish:* one transaction saves the result and adds the event to the outbox.

A crash between 3 and 4 asks the agent again. Today's adjudicator has the same small gap.

**§3 BigQuery is filled from the worker's database.** `runs.exported_at` is empty until BigQuery has the rows. A loop takes up to 50 finished runs, sends
them, and then sets the time. So BigQuery can be down without delaying a claim, and nothing is lost. A repeat uses the same `insertId`; BigQuery removes
most doubles, and the view `results` removes the rest. It is one HTTP call (`tabledata.insertAll`) with `httpx` and `google-auth`, so the large
BigQuery library is not needed.

**§4 The agent becomes a graph.** `graph.py` in `ai-pre-adjudication`: load → extract → check → compare → report, with one way back from check to extract if
the answer has the wrong form and at least 10 s are left. The nodes call the existing code (`documents.py`, `fake.py`, `gemini.py`,
`facts.py`); the second call moves out of `gemini.py` into the graph. Gemini is still called with `google-genai`, not through LangChain. The
state lives only during one request. *Extract* gets only the documents and the claim type, as today. *Compare* is
plain code, without a model. The step times and tokens are collected in `trace`. LangGraph brings the library LangSmith, which sends
data to an outside service if environment variables ask for it: tracing is switched off in code before the graph is loaded, and a test proves it.

**§5 The adjudicator joins two events.** Today's row per claim gets the columns `claim`, `assessment_received_at` and `assessment_failure`. The consumer of
`claim.submitted.v1` saves the claim; the new one, group `ai-results`, saves the report. Each then locks the row and decides if both are there, or if
rule 1 (too old) matches. The lock makes the order unimportant and allows one decision only. `rules.py` does not change. A report that
arrives after the decision is ignored; BigQuery has it.

*Not chosen:* putting the claim into the new event, so that the adjudicator reads one topic. The amount to be paid would then pass through the AI system.

**§6 Local.** New containers: `data-uploader`, its one-shot migration, `data-uploader-postgres` and `bigquery-emulator`. The database is a
container of its own because it is one on the virtual machine too, and because `init.sql` does not run again on existing volumes. `infra/local/setup.py`
also creates the second bucket, the dataset and the tables, from the same schema files that Terraform uses. `infra/local/results.py` shows
the stored results.

**§7 Terraform, written and tested with mocks only.** In `base`, kept: identity `sa-data-uploader`, APIs `bigquery`, dataset
`pre_adjudication` with two tables and the view. In `demo`: bucket `$PROJECT_ID-data-uploader-documents`, topic, subnet, fixed internal address, disk for the database, and the machine
`data-uploader-vm`. It runs Container-Optimized OS; a start script starts both containers, because Google has retired the simpler way of declaring
a container on a machine. (A script and not cloud-init: only a changed script makes Terraform replace the machine, and so gives it the new image, §8.) The agent's caller changes from `sa-adjudicator` to the worker, and its right on the claims bucket is removed.

**§8 Deployment.** GitHub checks the new service and stores its image, as for the others. It does not deploy to the machine; the next `up` does. The
reason is time: 034 decides whether more is needed.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/events/claim.pre-adjudicated.v1.schema.json`, its example, `README.md` | new, modify | §1 |
| `shared/contracts/openapi/ai-pre-adjudication.v1.yaml` | modify | Optional `claim`, `comparison` and `trace` |
| `services/data-uploader/` | new | §2, §3: `service.py`, `runs.py`, `copies.py`, `pre_adjudication.py`, `bigquery.py`, `database.py`, `messages.py`, `settings.py`, migration, tests |
| `services/ai-pre-adjudication/ai_pre_adjudication/graph.py` | new | §4 |
| `services/ai-pre-adjudication/ai_pre_adjudication/{main,gemini,facts}.py` | modify | Use the graph; one call per step |
| `services/adjudicator/adjudicator/{adjudication,database,messages,service,settings,__main__}.py`, migration `0003` | modify | §5 |
| `services/adjudicator/adjudicator/pre_adjudication.py` | delete | Moves to the worker |
| `compose.yaml`, `infra/local/{create-topics.sh,setup.py,README.md}` | modify | §6 |
| `infra/local/results.py`, `infra/bigquery/*.json` | new | §6: show results; one schema for local and cloud |
| `infra/terraform/{base,demo}/`, `infra/{status,deploy}.py` | modify | §7, §8 |
| `.github/workflows/data-uploader.yml`, `release.yml` | new, modify | §8 |
| `tests/repo/` | modify | New service, topic, workflow, resources |
| `docs/`, `specs/` | modify | T080, T081 |

## Data Structures & Interfaces

`claim.pre-adjudicated.v1`, key `claim_id`:

```json
{"claim_id": "...", "run_id": "...", "status": "COMPLETED", "failure_code": null, "assessment": {"...": "as in claim.adjudicated.v1"}, "completed_at": "..."}
```

`status` is `COMPLETED` with an assessment, or `UNAVAILABLE` with `assessment: null` and one of `DOCUMENT_NOT_FOUND`, `DOCUMENT_UNREADABLE`,
`TOO_MANY_PAGES`, `AGENT_UNAVAILABLE`, `ANSWER_UNUSABLE`.

Worker database: `runs` (`id`, `claim_id` unique, `source_event_id`, `claim`, `copies`, `status`, `failure_code`, `assessment`, `trace`, `comparison`,
`started_at`, `completed_at`, `exported_at`), and the three eventkit tables.

BigQuery dataset `pre_adjudication`:

| Table | One row per | Columns |
| --- | --- | --- |
| `runs`, partitioned by day of `completed_at`, clustered by `claim_id` | Run | IDs, claim type, claimed provider, date and amount, status, failure code, all facts, line items, comparison, model, prompt version, copied documents, times |
| `agent_steps`, partitioned by day of `completed_at` | Step of the agent | `run_id`, `claim_id`, step, attempt, result, duration, input and output tokens, `completed_at` |
| `results` (view) | Run | `runs` without doubles |

Settings of the worker: `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH`, `AI_PRE_ADJUDICATION_URL`, `AI_PRE_ADJUDICATION_AUTH`, `SOURCE_BUCKET`,
`DOCUMENTS_BUCKET`, `GCP_PROJECT`, `BIGQUERY_DATASET`; local only: `STORAGE_EMULATOR_HOST`, `BIGQUERY_EMULATOR_URL`.

## Techniques

- **New dependency:** `langgraph` 1.3 (MIT) in `ai-pre-adjudication` only. It brings `langchain-core` and `langsmith`. The user chose it (D-048).
- **New stand-in:** `ghcr.io/goccy/bigquery-emulator` 0.8.1, development only. Its description lists streaming inserts and views.
- **Topics:** five instead of four. The first start of the new group reads up to 7 days of old events; the adjudicator ignores reports for decided claims.
- **Connections:** the adjudicator now has three consumers and a relay on 2 database connections. Each holds one only for a short transaction.

Looked up on 2026-12-22: package versions, licenses and dependencies on PyPI; the emulator's releases and description; and that the storage stand-in
can copy an exact version. None of them has been run yet: T002 does that.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-17 | Docker, T070 | manual |
| AC-2 | `test_settings.py`, `tests/repo/test_boundaries.py` | unit |
| AC-3, AC-4 | `test_copies.py`: exact version, stop after each copy, repeat | unit, manual |
| AC-5, AC-12 | `test_pre_adjudication.py` (moved), `test_runs.py` | unit |
| AC-6, AC-8 | `test_assessments.py`, `test_graph.py` | unit |
| AC-7 | `test_graph.py`: all samples against the facts of today | unit, contract |
| AC-25 | `test_graph.py`: each value equal, different and missing; the reader is never given the claimed values | unit, contract |
| AC-26 | Staff pages in Docker, T070 | manual |
| AC-9, AC-10 | `test_graph.py`, `test_openapi.py`; tracing variables set, no connection attempted | unit |
| AC-11 | `test_messages.py`, `test_runs.py` | unit, contract |
| AC-13, AC-14 | Adjudicator `test_adjudication.py`: both orders, repeats, too old | unit |
| AC-15 | Adjudicator `test_settings.py` | unit |
| AC-16 | Existing contract and sample tests stay green; eight samples in Docker | unit, manual |
| AC-18 to AC-21 | `test_bigquery.py`: rows, failure, repeat, forbidden fields; emulator in T070 | unit, manual |
| AC-22 | T070 | manual |
| AC-23 | `infra/terraform/*/tests/`, `tests/repo/test_terraform.py` | unit |
| AC-24 | `tests/repo/test_status.py` | unit |

For 045: joining the two events and the export against real PostgreSQL; two workers on one claim; outages of storage, agent, BigQuery and the
worker's database; a stop during a run.

## Risks & Mitigations

- **An emulator behaves differently than described.** T002 tries copying and inserting first. Fallback for BigQuery: a small stand-in of our own
  that accepts the one call we use.
- **LangGraph adds much code for four steps.** Only `graph.py` knows it, so it can be removed without touching the API.
- **The machine has no internet access.** Google's documents list Cloud Run and Artifact Registry as reachable from inside, but were not
  clear about the DNS settings needed; PostgreSQL's image needs a source inside Google. 034 starts with a trial of both.
- **The machine is a single point of failure.** Accepted for this proof of concept: claims wait in Kafka for up to 7 days.
- **`main` differs from the cloud code that was tried for real.** The platform is down now. The next `up` is the one of 034.
- **The gate gets slower.** Now about 6 to 7.5 of 10 seconds, with one more project. Measured in T091.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec, plan and tasks reviewed together, as the user decided |
| II. Test-gated delivery | ✅ | Tests first in every group |
| III. Small dependencies | ⚠️ | LangGraph is larger than the task needs; chosen by the user as a learning goal (D-048) |
| IV. Memory maintained | ✅ | D-047 and D-048 written; D-049 on approval |
| V. Services independent | ✅ | Contract first; one task group per service; own database and bucket |
| VI. Events never lost | ✅ | Outbox, repeatable steps; BigQuery rows wait in the database |
| VII. AI reports, rules decide | ✅ | `rules.py` unchanged; the amount to pay never passes through the AI |
| VIII. Local first, cost aware | ✅ | Everything in Docker first; `down` deletes the machine |
| IX. Secure and fictional | ✅ | Own identity, no public address, outside tracing blocked, no claimant ID in BigQuery |
| X. Asynchronous Python | ✅ | `asyncio`; the storage library runs in its own threads |

## Decided by the User (2026-12-22)

- **P1** The join in the adjudicator (§5), rather than sending the claim through the AI system.
- **P2** PostgreSQL in a container on the virtual machine (spec Q7), rather than a third Cloud SQL instance.
- **P3** The dataset survives `down` (spec Q6).
- **P4** GitHub only stores the worker's image; the machine gets it with the next `up` (§8).
