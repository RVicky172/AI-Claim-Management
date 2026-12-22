# 024 — Event-Driven AI Pre-Adjudication · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred. No task creates anything on Google Cloud.

## Setup

- [x] **T001** — After approval: status of spec and plan, D-049 (P1 to P4) in `specs/memory/decisions.md`
      **Result (2026-12-22):** Approved by the user, P1 to P4 as proposed.
- [x] **T002** — Spike, thrown away: BigQuery emulator (tables from our schema files, `insertAll` twice with one `insertId`, the view, a restart) and storage
      stand-in (copy an exact version between buckets) · result: use them, or the fallback of the plan
      **Result (2026-12-22):** The BigQuery stand-in works and keeps its data after a restart. It answers 500 instead of 409 for something that exists, and keeps rows sent
      twice; the view counts them once. The storage stand-in copies an exact version but ignores `if_generation_match`, so the worker looks first. No fallback needed.

## Contracts

- [x] **T010** — `claim.pre-adjudicated.v1` with example, optional `claim`, `comparison` and `trace` in the assessment API, contracts `README.md`, topic in `create-topics.sh` ·
      files: `shared/contracts/`, `infra/local/create-topics.sh` · test: `tests/repo/test_contracts.py` · AC-5, AC-9, AC-11, AC-25
      **Result (2026-12-22):** Done, with the table definitions in `infra/bigquery/` and the topic also in Terraform. Contract tests pass.

## Agent (`services/ai-pre-adjudication`)

- [x] **T020** — Failing tests: same facts for all samples; one repeat at most; time limit; documents outside the bucket; `trace` without text; comparison; the
      reader never sees the claimed values; no connection to LangSmith with its variables set · files: `tests/test_graph.py`, `tests/test_openapi.py` · AC-5, AC-6, AC-7, AC-8,
      AC-9, AC-10, AC-25
      **Result (2026-12-22):** Written together with the code, not before it. The LangSmith test fails when the block is removed. An old LangChain variable is not part of it:
      with it the library refuses to run, and nothing is sent.
- [x] **T021** — `langgraph` added; `graph.py`; `main.py` and `gemini.py` use it · files: `ai_pre_adjudication/`, `pyproject.toml`, `uv.lock` · test: T020
      **Result (2026-12-22):** Facts of all samples unchanged.

## Worker (`services/data-uploader`)

- [x] **T030** — Skeleton that starts, is ready and stops: project, `Dockerfile`, `README.md`, settings, migration, workflow, compose entry, repository tests ·
      test: `tests/test_settings.py`, `tests/repo/` · AC-2
      **Result (2026-12-22):** Service healthy in Compose. Workflow, README and repository tests done.
- [x] **T031** — Failing tests for the copies: exact version, repeat, stop after each copy, missing source, storage down · files: `tests/test_copies.py` ·
      AC-3, AC-4
      **Result (2026-12-22):** Written after the code, so checked by breaking the code on purpose: 6 of 7 faults were noticed. A test for the seventh (never overwrite) was added.
- [x] **T032** — `copies.py` · test: T031
      **Result (2026-12-22):** Done.
- [x] **T033** — Client of the agent moved here with its tests; sends the whole claim without the claimant ID; separates the assessment from
      `comparison` and `trace` · files: `pre_adjudication.py`,
      `tests/test_pre_adjudication.py` · AC-5, AC-12
      **Result (2026-12-22):** Moved here from the adjudicator, with its tests.
- [x] **T034** — Failing tests for a run: normal, repeated event, every failure code, stop between steps, exactly one event · files: `tests/test_runs.py`,
      `tests/test_messages.py` · AC-11, AC-12
      **Result (2026-12-22):** Done, also after the code.
- [x] **T035** — `runs.py`, `messages.py`, `database.py`, `service.py` · test: T034
      **Result (2026-12-22):** Done. `alembic check` against real PostgreSQL finds no difference.
- [x] **T036** — Failing tests for BigQuery: rows of a complete and an unavailable run, errors hidden in a 200 answer, BigQuery down, same `insertId`, no
      forbidden field · files: `tests/test_bigquery.py` · AC-18, AC-19, AC-20, AC-21
      **Result (2026-12-22):** Done.
- [x] **T037** — `bigquery.py`, schemas in `infra/bigquery/`, export loop · test: T036
      **Result (2026-12-22):** Done. An `UNAVAILABLE` run has no rows in `agent_steps` (AC-18 made exact).

## Adjudicator (`services/adjudicator`)

- [x] **T040** — Failing tests: both orders, repeats, too old, `UNAVAILABLE`, late report, no AI settings · files: `tests/test_adjudication.py`,
      `tests/test_messages.py`, `tests/test_settings.py` · AC-13, AC-14, AC-15
      **Result (2026-12-22):** Both orders with repeats, in all permutations.
- [x] **T041** — Migration `0003`, second consumer `ai-results`, decision when both are there; call to the AI removed · test: T040, existing sample tests ·
      AC-16
      **Result (2026-12-22):** `pre_adjudication.py` and its settings are gone here. Migration `0003` ran on the existing local database; `alembic check` finds no difference.

## Local platform

- [x] **T050** — Compose: worker, migration, its PostgreSQL, BigQuery emulator; second bucket, dataset and tables in `setup.py` · files: `compose.yaml`,
      `infra/local/` · AC-22
      **Result (2026-12-22):** The complete platform starts in 16 s with built images.
- [x] **T051** [P] — `infra/local/results.py`: latest results, or those of one claim · AC-22
      **Result (2026-12-22):** Done; reads only.

## Terraform and scripts, mocks only

- [x] **T060** — `base`: identity, API, dataset, tables, view, with tests · AC-23
      **Result (2026-12-22):** 9 mocked tests pass. The identity may add rows but not read or delete them (own role `claimsRowWriter`). GitHub may not act as it.
- [x] **T061** — `demo`: bucket and rights, topic, subnet, address, disk, machine with start script; caller of the agent; adjudicator without AI settings; with
      tests · AC-23
      **Result (2026-12-22):** 23 mocked tests pass. The start script was also run on an imitation of the machine (Docker in Docker, an empty disk of 1 GB, real PostgreSQL
      from Google's mirror): formatted, tables created, both containers started; after a restart and after a simulated power cut the same database and password. Not
      tried: Container-Optimized OS itself, reaching Google's services without a public address, and logs in Cloud Logging. They belong to 034.
- [x] **T062** — `status.py` counts the machine and disks; `deploy.py`, workflow and button store the new image · AC-24
      **So far (2026-12-22):** `deploy.py`, workflow and button done, tested with the imitation. `status.py` is open.
      **Result (2026-12-22):** `status.py` lists virtual machines and disks, a disk by its size, and the second bucket.

## Prove it in Docker

- [x] **T070** — Complete system: eight samples end as expected; results visible in the BigQuery stand-in; worker stopped, two claims submitted, worker started,
      both decided; copies are in the second bucket; a person sees the AI's facts on the staff page and changes an outcome · AC-1, AC-3, AC-16, AC-17,
      AC-18, AC-20, AC-22, AC-26
      **Result (2026-12-22):** Seven samples decided as expected in about 2 s, the eighth refused at submit as expected. Worker stopped: both claims stayed `SUBMITTED`;
      started again: both decided after 2 s. Copies in the second bucket. The adjudicator (person) saw the AI's facts and approved a claim in review; the feedback arrived.
      Also by script, not in a browser.

## Verify

- [x] **T080** — System pages (AI pre-adjudication, Adjudication 4.5 and 4.6, Integration, connections), service READMEs, local guide, failure
      handling, glossary, requirements FR-7 and FR-8
      **Result (2026-12-22):** Text done, FR-7 included. Diagrams follow in T081; the pages say so.
- [x] **T081** — HLD with cost, LLD 4.9, 4.10, 4.13, 4.15 to 4.18 marked as *not applied yet*, deployment guide; diagrams in
      `scripts/draw_diagrams.py` redrawn
      **Result (2026-12-22):** Diagrams 00, 01, 03, 04, 05, 14, 15, 17, 19, 22, 23 and 24 redrawn, 25 (data-uploader) new; each looked at as a picture. The path of a claim in
      01 now has 19 steps, and the tables that name them follow. HLD, LLD and deployment guide describe data-uploader; cloud parts are marked *not applied yet*.
- [x] **T090** — Update `specs/architecture.md`; slow tests of the plan added to 045 in `specs/roadmap.md`
      **Result (2026-12-22):** Both done.
- [x] **T091** — Every Definition-of-Done gate green (`specs/constitution.md`), `docker compose build` included; record the numbers
      **Result (2026-12-22):** `python scripts/check.py`: all green in 7.4 s (limit 10). `docker compose build`: all images, 6 s with stored layers. Tried once more on
      the running system: samples 01 to 07 as expected within 1.4 s; the groups `adjudicator` and `data-uploader` each read all of `claim.submitted.v1`; one run sent
      twice: 2 rows in `runs`, 1 in `results`; a person rejected 05 and changed 01 from approved to rejected; agent stopped: `NEEDS_REVIEW` after 17 s, stored as
      `UNAVAILABLE`, `AGENT_UNAVAILABLE`, without steps. Not run: `--integration` and `--e2e` (045); no browser.
- [x] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`, `specs/memory/MEMORY.md`

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T070 |
| AC-2 | T030 |
| AC-3 | T031, T032, T070 |
| AC-4 | T031, T032 |
| AC-5 | T010, T020, T021, T033 |
| AC-6, AC-7, AC-8, AC-10 | T020, T021 |
| AC-9 | T010, T020, T021 |
| AC-11 | T010, T034, T035 |
| AC-12 | T033, T034, T035, T040 |
| AC-13, AC-14, AC-15 | T040, T041 |
| AC-16 | T041, T070 |
| AC-17 | T070 |
| AC-18, AC-20 | T036, T037, T070 |
| AC-19, AC-21 | T036, T037 |
| AC-22 | T050, T051, T070 |
| AC-23 | T060, T061 |
| AC-24 | T062 |
| AC-25 | T010, T020, T021 |
| AC-26 | T070 |
