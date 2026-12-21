# 022 — Outcome Saved and Shown · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. In every task the test is written first and must fail before the code
makes it pass. Files without a folder are in `services/claims-api/`. When a task is done, tick it and add a **Result** note.

## Setup

- [x] **T010** — Contract, its own change (plan §1): description of `Claim.decision.reason_codes`; web types generated again ·
      files: `shared/contracts/openapi/claims-api.v1.yaml`, `services/web/src/api-types.ts` · test: `contract.test.ts` (fails
      after the contract edit, passes after `npm run api-types`); `test_openapi.py`
      **Result (2026-12-21):** description added, no field or rule changed; `api-types.ts` generated again. New
      `test_openapi.py` check (description names `SUSPICIOUS_CONTENT`, no `minItems`) failed before the edit. Found on the
      way: Vite 8 refuses `?raw` files outside `services/web`, hidden until now by a cached transform of the old contract;
      `vite.config.ts` now allows `shared/contracts`. `python scripts/check.py`: all 6 green, 3.7 s.
- [x] **T011** `[P]` — Settings of claims-worker: `DATABASE_URL`, `STUCK_AFTER_MINUTES`, `STUCK_CHECK_MINUTES` · files:
      `claims_api/settings.py` · test: `test_settings.py`: defaults; `0`, `-1`, `abc`, `1.5` stop the start naming the setting
      **Result (2026-12-21):** `WorkerSettings.from_env` with `DATABASE_URL`, `STUCK_AFTER_MINUTES` (15),
      `STUCK_CHECK_MINUTES` (5). An empty value means the default, as for the other settings. `0`, `-1`, `abc`, `1.5` and
      `²` stop the start with "NAME must be a whole number of 1 or more". 14 tests in 0.02 s; both checks caught when
      broken. The worker uses the class from T034. `python scripts/check.py`: all 6 green, 3.7 s.

## Core

- [x] **T020** — Pure rules: `Outcome`, `on_outcome` for every status, `for_claimant` · files: `claims_api/rules.py` · test:
      `test_rules.py`
      **Result (2026-12-21):** `Outcome`, `OnOutcome`, `on_outcome` (exhaustive `match`, checked by mypy) and
      `for_claimant` in `rules.py`. 10 new tests, one also comparing `Outcome` with the event's JSON schema; a draft
      treated as unknown, and the suspicion let through, were both caught. `python scripts/check.py`: all 6 green, 3.7 s.
- [x] **T021** — Form of `claim.adjudicated.v1`: strict, extra fields ignored, AI report kept raw, error texts with field names
      only · files: `claims_api/results.py` · test: `test_results.py`: valid events for every outcome and reason code, compared
      with the JSON schema; each wrong field; empty `reason_codes`; a marker value never in the error text
      **Result (2026-12-21):** `results.read(event)` and `ReasonCode`. 46 tests in 0.27 s: 14 valid events (every
      outcome and code, AI report missing, null, minimal or with extra fields) and 24 wrong ones, each also judged by the
      JSON schema, which agrees every time; no marker value in any error text. Beyond the plan (D-027): the AI report's
      fields are checked, and NUL or half characters make the event dead. Caught when broken: empty codes allowed (1
      test), values in the error text (15 tests). `python scripts/check.py`: all 6 green, 4.0 s.
- [x] **T022** — Columns `decision` and `assessment`, check `ck_claims_decision`, index `ix_claims_waiting`, migration 0002 ·
      files: `claims_api/database.py`, `migrations/versions/0002_outcomes.py` · test: types and lint now; each new query compiles
      for PostgreSQL; `alembic check` against the running database in T040
      **Result (2026-12-21):** columns `decision` and `assessment` (both JSONB, `none_as_null`), checks
      `ck_claims_decision` and `ck_claims_assessment`, partial index `ix_claims_waiting`, migration 0002 written by hand.
      `test_database.py`, 5 tests in 0.30 s: PostgreSQL DDL of the table and index, and the migration repeats the same
      check texts and index (a changed check in the migration was caught). `alembic check` waits for T040. `python
      scripts/check.py`: all 6 green, 3.7 s.

## Integration

- [x] **T030** — Save one outcome: `Results.handle` with `Store`; logs · files: `claims_api/results.py` · test:
      `test_results.py` with a store in memory: `SUBMITTED` claim saved with history and AI report; same event twice; decided
      claim ignored with a warning; unknown claim and draft dead; nothing saved when a step fails; marker words never in the log
      **Result (2026-12-21):** `Results.handle`, `Change`, `Saved`, `Store` in `results.py`. The store gets `apply`, which
      uses `on_outcome`, so the in-memory store holds no rules. 13 new tests (59 in the file, 0.24 s). Caught when broken:
      saving over a decided claim (3 tests), the summary in the log (1).
- [x] **T031** — `Database.save`: one transaction with `first_time`, `FOR UPDATE`, update `WHERE status = 'SUBMITTED'`, history ·
      files: `claims_api/database.py` · test: statements compile for PostgreSQL; real PostgreSQL by hand in T040, repeatable in
      045
      **Result (2026-12-21):** `Database.save`. Statements checked as PostgreSQL gets them through a recording engine:
      `first_time`, `SELECT … FOR UPDATE`, `UPDATE … WHERE status = 'SUBMITTED' RETURNING`, history; repeat, ignore, fault
      and a claim changed under the lock. Caught: no lock, no status condition. Found on the way: 7 integration tests set
      decided statuses without a decision, which `ck_claims_decision` now refuses; they use `SET_STATUS` in `conftest.py`
      and pass again (run once, 5.6 s).
- [x] **T032** `[P]` — The claimant sees the decision, without `SUSPICIOUS_CONTENT`, never the AI report · files:
      `claims_api/claims.py` · test: `test_claim_view.py`: a stored decision becomes the claimant's `Decision`; suspicious code
      gives `[]`; no field named `assessment` in the claimant's model or the OpenAPI document
      **Result (2026-12-21):** `Decision` and `decision_for_claimant` in `claims.py`; `adjudication_id` stays inside. 4
      tests, 0.9 s. Caught: suspicion let through (3 tests).
- [x] **T033** `[P]` — Stuck-claim check: at start and every interval, 100 lines and the rest, failures logged, read only ·
      files: `claims_api/stuck.py`, `claims_api/database.py` (`find_stuck`) · test: `test_stuck.py` with pretended clock and
      sleep; `find_stuck` is a `SELECT` with `LIMIT 100`
      **Result (2026-12-21):** `stuck.py` and `Database.find_stuck` (one query, window count). The wait between checks
      ends at once on stop, or claims-worker would need up to 5 minutes to stop. 6 + 2 tests. Caught: no `LIMIT`, a
      `FOR UPDATE` in the query.
- [x] **T034** — claims-worker runs relay, consumer and check · files: `claims_api/worker.py` · test: `test_worker.py`: ready only
      while running; ends if any of the three parts fails; invalid setting stops it at start
      **Result (2026-12-21):** relay, consumer (`claims-results`, `claim.adjudicated.v1`, `claims.dead-letter.v1`) and
      stuck check in one `TaskGroup`; `WorkerSettings` read at start. 7 tests, 0.45 s. Caught: a wrong group name.
- [x] **T035** `[P]` — Website: outcome section, asking again every 5 s for 2 min, announcement, "takes longer" note · files:
      `services/web/src/features/claims/ClaimPage.tsx`, `use-outcome.ts`, `outcome.test.tsx`, `claims.test.tsx` · test:
      `outcome.test.tsx` with fake timers: shown fields; no reason code or AI text; stops after 24 requests, on leaving, after
      the outcome; status region announces; `claims.test.tsx`: list shows Approved, Rejected, In review
      **Result (2026-12-21):** `use-outcome.ts` (one request at a time, at most 24), outcome section, status region
      present from the start (visible, without margin while empty), "takes longer" note; `statusName` exported from
      `parts.tsx`. 5 + 1 tests; web 62 tests in 2.3 s. Caught: no cleanup on leaving, 30 requests, reason codes shown.

## Verify

- [x] **T040** — Try it once in Docker (plan §8): migration and `alembic check`; samples 01 to 08 through claims-api, within
      60 s; sample 07 shows `reason_codes: []`; event sent again changes nothing; one claim left `SUBMITTED` with short
      settings is reported; no private values in the logs; note times
      **Result (2026-12-21):** `docker compose up --build --wait` 15 s; migration at 0002, `alembic check`: no difference.
      At start claims-worker saved the 439 outcomes 021 had left in Kafka in about 1 s, none failed; every decided claim
      has a decision. Samples 01 to 07 as in `claim.json`, each within 1.0 to 1.1 s; 07 shows `reason_codes: []` and the
      neutral text while the database keeps `SUSPICIOUS_CONTENT` and the AI report; 08 refused with 422. Sample 02's
      event produced again: `event_already_processed`, still 3 history entries. With both settings at 1 and the
      adjudicator stopped, a submitted claim was logged `claim_stuck` with ID and `minutes_waiting: 1` only, and decided
      after the restart. None of 25 private values (claimant IDs, providers, summaries, amounts, AI notes) in the
      worker's log. Seen: the check at start ran before the backlog was saved and named 100 + 339 claims about to be
      decided; noted in `docs/system/04-failure-handling.md`.
- [x] **T041** — Check the slow tests of this feature on the list of 045 · files: `specs/roadmap.md`
      **Result (2026-12-21):** the 022 line was there; added the stuck-claim query against real PostgreSQL.
- [x] **T090** — Update `README.md`, `specs/architecture.md`, `docs/gcp/03-low-level-design.md` (4.4 columns, 4.5 claims consumer),
      `docs/system/04-failure-handling.md` (settings of the check)
      **Result (2026-12-21):** all five updated, also `services/claims-api/README.md` (settings, outcomes).
- [x] **T091** — Every Definition-of-Done gate green: `python scripts/check.py`, `docker compose build`; record the numbers
      **Result (2026-12-21):** `python scripts/check.py` all 6 green in 3.7 s; `docker compose build` 6 s; claims-api
      image 263 MB, web 61 MB. Contract checks (web types, OpenAPI) pass; samples as expected (T040).
- [x] **T092** — Tick the proven criteria, set the status, update `roadmap.md`, `progress.md` and `MEMORY.md`
      **Result (2026-12-21):** 16 of 21 criteria proven; AC-4, AC-13, AC-18, AC-19, AC-20 wait for 045. Implemented.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2 | T030, T031, T040 |
| AC-3 | T021, T030, T032 |
| AC-4, AC-5 | T030, T031, T040 (repeatable in 045) |
| AC-6, AC-7 | T020, T030 |
| AC-8 | T021, T030 |
| AC-9, AC-11, AC-12 | T035 |
| AC-10 | T010, T020, T032, T040 |
| AC-13 | T035 (keyboard in 045) |
| AC-14, AC-15, AC-17 | T033, T040 |
| AC-16 | T011, T034 |
| AC-18 | T040 (repeatable in 045) |
| AC-19, AC-20 | T041 (045) |
| AC-21 | T021, T030, T033, T040 |
