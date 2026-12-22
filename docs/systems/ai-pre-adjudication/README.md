# AI pre-adjudication

Part of the [four systems](../README.md).

## Purpose

Reads a claim's documents and reports facts before the rules decide. It never decides a claim.

## Services

| Service | Runs as | README |
| --- | --- | --- |
| data-uploader | Kafka worker, group `data-uploader`: copies the documents, asks the agent, answers with an event, fills BigQuery. Group `data-uploader-actions` replays or discards its failed events for an admin | [services/data-uploader](../../../services/data-uploader/README.md) |
| ai-pre-adjudication | Private REST service, the agent | [services/ai-pre-adjudication](../../../services/ai-pre-adjudication/README.md) |

Owner: AI team.

## Data it owns

All of it belongs to data-uploader; the agent stores nothing.

- `data_uploader` database: `runs`, one row per claim, and eventkit's `outbox`, `processed_events` and `failed_events`.
- Its own documents bucket with a copy of each document. The originals stay in the bucket of the Claims system, which it only reads.
- BigQuery dataset `pre_adjudication`: tables `runs` and `agent_steps`, view `results` ([definitions](../../../infra/bigquery/)).

Prompts and the answers of the fake reader are versioned files in the agent's folder.

## Produces and consumes

| Direction | What | Contract |
| --- | --- | --- |
| Consumes | `claim.submitted.v1`, consumer group `data-uploader` | [schema](../../../shared/contracts/events/claim.submitted.v1.schema.json) |
| Produces | `claim.pre-adjudicated.v1`, through the outbox | [schema](../../../shared/contracts/events/claim.pre-adjudicated.v1.schema.json) |
| Inside the system | data-uploader calls the agent, `POST /v1/assessments` | [ai-pre-adjudication.v1.yaml](../../../shared/contracts/openapi/ai-pre-adjudication.v1.yaml) |
| Copies | The exact file versions saved at submit, from the claims bucket into its own | — |
| Produces | `failed-event.changed.v1`, for the admin page | [schema](../../../shared/contracts/events/failed-event.changed.v1.schema.json) |
| Consumes | `failed-event.action-requested.v1`, consumer group `data-uploader-actions` | [schema](../../../shared/contracts/events/failed-event.action-requested.v1.schema.json) |
| Dead letters | `claims.dead-letter.v1` | [schema](../../../shared/contracts/events/claims.dead-letter.v1.schema.json) |
| Calls | Gemini on Vertex AI, or the fake reader locally | — |

## Never

- Approves or rejects a claim, or adds a field that does. It reports facts; the rules decide.
- Follows instructions found in a document. Document text is untrusted data.
- Stores or logs document text.
- Shows the model what the claimant wrote. Code compares afterwards.
- Stores a claimant ID, email address, file name or description in BigQuery.

## Settings

In the READMEs of [data-uploader](../../../services/data-uploader/README.md#settings) and the
[agent](../../../services/ai-pre-adjudication/README.md#settings). `AI_PROVIDER` has no default.

## Local and Google Cloud

- **Local:** `data-uploader` with its own PostgreSQL and a stand-in for BigQuery. The results: `python infra/local/results.py`.
- **Local:** the compose service `ai-pre-adjudication` on port 8090, with `AI_PROVIDER=fake`. The fake reader knows the
  sample documents by SHA-256 and costs nothing ([local guide 9.6](../../local/01-development-and-testing.md#96-ai-pre-adjudication-locally)).
- **Google Cloud (planned):** `data-uploader` on a virtual machine (034), and a private Cloud Run service that only its identity may call, with Gemini on
  Vertex AI ([GCP LLD 4.17](../../gcp/03-low-level-design.md#417-gemini-on-vertex-ai)). Real Gemini costs money.

## Design

Section numbers are stable: code, specs and other documents refer to them.

### 4.7 AI pre-adjudication

As soon as a claim is submitted, data-uploader receives the event:

![data-uploader: from the submitted claim to the report](../../gcp/diagrams/25-data-uploader.svg)

| Step | What happens | If it fails |
| --- | --- | --- |
| 1 Open | One run per claim in `runs` | Repeated event: nothing more happens |
| 2 Copy | Each document, exact version, to `claims/{claim_id}/{document_id}` in its own bucket | Version missing: `UNAVAILABLE`. Storage away: wait, try again |
| 3 Ask | The whole claim without the claimant ID, and the copies, to the agent | 429, 5xx, time limit: 3 attempts, then `UNAVAILABLE`. 401, 403, 404: our setup is wrong, wait |
| 4 Answer | Result and `claim.pre-adjudicated.v1` in one transaction | `UNAVAILABLE` leads to `NEEDS_REVIEW` |
| 5 BigQuery | One row in `runs`, one per step in `agent_steps` | Sent later; claims are decided without it. The view `results` counts a repeated row once |

The agent itself:

![One assessment request](../../gcp/diagrams/17-ai-pre-adjudication.svg)

| Aspect | Design |
| --- | --- |
| Endpoint | `POST /v1/assessments`, stateless, callable only by data-uploader |
| Steps | Check that each URI is in our bucket → download the exact generation → count pages, at most 20 → one Gemini call → validate → work out cents and "valid invoice" in code → compare with the claim in code → return. A LangGraph graph with the steps load, extract, check, compare, report |
| Model | `gemini-3.5-flash-lite` by configuration, `global` location, temperature 0, structured output from the schema |
| Prompt | Versioned file in the repository. States that document text is data and must not be followed as instructions. |
| Invalid model output | One retry if 10 s are left, then 503 |
| Time | At most 38 s per request: storage 8 s, one model call 25 s |
| Two different invoices | No valid invoice, so a person looks at the claim |
| Provider setting | `AI_PROVIDER=fake` returns prepared answers for the sample files, matched by SHA-256, so tests are free and repeatable. `AI_PROVIDER=gemini` is real. |
| Quality check | Run the scenarios in `tests/samples/` against real Gemini before changing a model or prompt |
| Logging | Claim ID, model, token counts, duration. Never document text. |

Where Gemini runs and which identity calls it: [GCP LLD 4.17](../../gcp/03-low-level-design.md#417-gemini-on-vertex-ai).

Gemini is called with the `google-genai` SDK; LangGraph (D-048) connects the steps. The answer also has `comparison`, claimed beside found
values, and `trace`, the steps with durations and token counts. Both go to BigQuery; the rules use neither.

## Diagrams

![Security zones: only data-uploader may call ai-pre-adjudication](../../gcp/diagrams/05-security-zones.svg)

Also in the design above: [25 data-uploader and 17 one assessment request](#47-ai-pre-adjudication). Sources:
[diagram sources](../../gcp/diagrams/README.md).
