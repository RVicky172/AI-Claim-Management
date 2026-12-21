# 012 — Submit a Claim · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Contract first.** `submitClaim` gets 503, and `errors` may also name documents in a 409. Additions only. Own commit. The
event contract stays as it is.

**§2 Order of work.** Storage is slow and must not hold a database connection, so submitting has three steps:

1. **Read** the own claim (404 if none). If it is no longer a draft, return it as it is: 202, no storage, no event.
2. **Look at the files**, without a database connection.
3. **Save** in one transaction: `UPDATE … WHERE status = 'DRAFT'`, file versions, history, event in the outbox.

Ten clicks at once all reach step 3, but only one update finds a draft. The others change nothing and return the submitted
claim. No lock and no extra table is needed.

**§3 Looking at the files.** One list request gives size, type and version (*generation*) of every file. Then the first 16
bytes are read **of exactly that version**, all files at once. Tried on 2026-12-20: 2 ms per file, also for 5 MiB, and
reading another version fails. These calls use the threads and the 4-second limit of 011.

**§4 Judging them.** `storage.py` only reports facts; `rules.py` compares them with what was declared, without any I/O:

| Type | First bytes |
| --- | --- |
| PDF | `%PDF-` |
| PNG | `89 50 4E 47 0D 0A 1A 0A` |
| JPEG | `FF D8 FF` |

Missing files are reported first (409), then wrong ones (422). Documents are named by place, `documents.0`, the same way as
wrong fields when a claim is created. The website knows which file that is; the answer needs no file name.

**§5 The event.** Built from the saved claim and added with eventkit's `add_event` in the same transaction. It takes the trace
ID of the request along.

**§6 claims-worker.** A second program in the same image, `python -m claims_api.worker`. For now it runs only eventkit's outbox
relay; 022 adds the consumer for outcomes beside it. It needs the database and Kafka, and no other setting. A file shows
that it is running, as in the adjudicator; the container health check looks for it.

**§7 The API stays away from Kafka.** It has no Kafka setting and opens no connection. That is why an outage of Kafka cannot
reach the claimant.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | §1 |
| `services/claims-api/claims_api/rules.py` | modify | First bytes; does a stored file match? |
| `…/storage.py` | modify | `look_at`: facts about the stored files |
| `…/claims.py` | modify | `submit_claim`, the event |
| `…/database.py` | modify | Conditional status change, file versions; pool size as an argument |
| `…/routes.py`, `…/errors.py` | modify | `submitClaim`; two new problems |
| `…/worker.py` | new | Start and stop of claims-worker |
| `services/claims-api/tests/` | new, modify | Tests below |
| `compose.yaml` | modify | Container `claims-worker` |
| `tests/e2e/test_submit.py`, `claims_client.py`, `conftest.py` | new | From the form to Kafka, with outages; shared helpers |
| `services/claims-api/README.md`, `docs/gcp/03-low-level-design.md` | modify | Worker, settings, first bytes |

No table changes: `submitted_at`, `generation` and `outbox` exist since 010. No new library.

## Data Structures & Interfaces

```python
@dataclass(frozen=True)
class StoredFile:
    size_bytes: int
    content_type: str
    generation: int
    first_bytes: bytes


# storage.py: files that have not arrived are missing in the answer
async def look_at(claim_id: UUID, files: Iterable[File]) -> dict[UUID, StoredFile]: ...


# rules.py
def is_as_declared(content_type: ContentType, size_bytes: int, stored: StoredFile) -> bool: ...


# claims.py
async def submit_claim(engine, storage, caller, claim_id: UUID, now: datetime) -> Claim: ...


# database.py: False if the claim was no longer a draft
async def mark_submitted(connection, claim_id: UUID, now: datetime) -> bool: ...
```

| New error code | Status |
| --- | --- |
| `DOCUMENTS_MISSING`, with `errors` per document | 409 |
| `DOCUMENT_CONTENT_MISMATCH`, with `errors` per document | 422 |

| Setting of claims-worker | |
| --- | --- |
| `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH` | As in eventkit |
| `READY_FILE` | Exists while the program runs |

## Techniques

- **Exactly one event, at least once sent.** The transaction makes exactly one outbox row. After a crash the relay may send it
  twice with the same `event_id`; consumers drop the second (feature 001).
- **Connections:** the API keeps its 4, the worker gets 3.
- **Time** is passed in as an argument; `submitted_at`, history and event show the same moment.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-5, AC-7, AC-8 | `tests/integration/test_submit.py` | integration |
| AC-6 | `tests/test_rules.py`: each type against each other; `test_submit.py` with real files | unit, integration |
| AC-9 | `test_submit.py`: size of every answer from storage, 5 MiB file | integration |
| AC-10 | `test_submit.py`: failure after each of the four writes | integration |
| AC-11 | `test_submit.py`: outbox row against the schema, searched for private values | integration |
| AC-12, AC-13 | `tests/e2e/test_submit.py`: reads Kafka | e2e |
| AC-14, AC-15, AC-17 | `tests/e2e/test_submit.py`: stops and starts containers | e2e |
| AC-16 | `test_submit.py`: stand-in paused, 10 waiting, reading still fast | integration |
| AC-18 | `test_submit.py`: whole log and all errors searched | integration |
| AC-19 | Each integration answer is compared with the contract | integration |
| Sample 08 | `tests/e2e/test_submit.py`: refused with 422; all other samples accepted | e2e |
| Speed, image size | Measured and noted in `tasks.md` | manual |

## Risks & Mitigations

- **Tests that stop Kafka could disturb others.** They start it again and wait for it even when they fail, and run last.
- **Some unusual PDFs have other bytes before `%PDF-`.** They are refused. Accepting them would mean searching the file and
  weaken the check; the claimant can save the PDF again.
- **The worker runs but cannot send**, for example because a topic is missing. It stays healthy on purpose, since a restart
  would not help, and logs `outbox_not_sent`. An alert on the age of unsent events comes in 043.
- **Copies of the stand-in and the real storage differ.** Reading a range of an exact version is standard there; 032 checks it.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Every criterion has a test |
| III. Small dependencies | ✅ | Nothing new |
| IV. Memory maintained | ✅ | D-020 |
| V. Independent services | ✅ | Contract first, own commit; only claims-api changes |
| VI. Events never lost | ✅ | Outbox in the same transaction; outages tested |
| VII. AI reports, rules decide | — | Not touched |
| VIII. Local first | ✅ | Whole path runs in Docker |
| IX. Secure and fictional | ✅ | File content checked; no names in event or log |
| X. Asynchronous Python | ✅ | Storage and Kafka calls in threads |
