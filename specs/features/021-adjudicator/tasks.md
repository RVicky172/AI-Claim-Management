# 021 — Adjudicator · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. In every task the test is written first and must fail before the code
makes it pass. Files without a folder are in `services/adjudicator/`. When a task is done, tick it and add a **Result** note.

## Setup

- [x] **T010** — Facts of the samples, its own change (plan §7): the script also writes `facts.json`; ai-agent tests its reader
      against it; the copy of the rules there is deleted · files: `scripts/generate_sample_documents.py`,
      `tests/samples/*/facts.json`, `tests/samples/README.md`, `services/ai-agent/tests/test_fake.py` · test: `test_fake.py`
      _Result 2026-12-20: Seven `facts.json` written; documents and fake answers came out unchanged. The 14 new test cases failed
      before the files existed. Until T022 no test checks that the facts lead to the expected outcome._
- [x] **T011** `[P]` — Libraries and settings · files: `pyproject.toml`, `uv.lock`, `adjudicator/settings.py` · test:
      `test_settings.py`: defaults, each invalid value, missing `AI_AGENT_AUTH`
      _Result 2026-12-21: 16 cases. No new library: all six were already approved and used in the repository._

## Core

- [x] **T020** — Form of the received event and of the facts, including the refused characters, `NaN` and private values in
      error texts · files: `adjudicator/messages.py` · test: `test_messages.py`, compared with the contracts
      _Result 2026-12-21: Each wrong claim is also checked against the JSON schema, so the model and the contract agree. Strict
      mode refused every day given as text; fixed by converting the day in the validator (learnings)._
- [x] **T021** — The nine rules, limits and fixed texts · files: `adjudicator/rules.py` · test: `test_rules.py`: each rule, both sides
      of each limit, several conditions at once, names
      _Result 2026-12-21: A rule-6 case for no line items with a total of 0 was added, after a deliberately broken guard went
      unnoticed. Breaking the 180-day and 0.80 limits on purpose also makes tests fail._
- [x] **T022** — Samples 01 to 07 give their expected outcome · files: none beyond T010 and T021 · test: `test_samples.py`
      _Result 2026-12-21: Samples 01 to 07 give the outcome and reason code of their `claim.json`._
- [x] **T023** — The event to send, for every reason code · files: `adjudicator/messages.py` · test: `test_messages.py`
      _Result 2026-12-21: The event fits `claim.adjudicated.v1` for every reason code, with and without facts._
- [x] **T024** `[P]` — Ask the AI agent: attempts, waits, 45 seconds, size limit, token, trace · files: `adjudicator/agent.py` · test:
      `test_agent.py`: every row of the table in plan §3, and the request sent
      _Result 2026-12-21: No test waits; dropping the second wait on purpose makes 8 tests fail. Whole service: 149 tests in
      about 0.4 s._

## Integration

- [x] **T030** — Handle one claim: open, ask, keep facts, decide; logs · files: `adjudicator/adjudication.py` · test:
      `test_adjudication.py` with a store in memory: event twice, second event, stop after the facts are saved, marker words never
      in the log
      _Result 2026-12-21: 11 cases. `finish` takes a `Conclude` instead of `decide`, because the event needs the row's ID;
      plan updated. Without facts from the agent nothing is saved, and the row's facts decide, also when another instance
      saved them first._
- [x] **T031** — Table, the three transactions, first migration · files: `adjudicator/database.py`, `alembic.ini`, `migrations/` ·
      test: types and lint now; real PostgreSQL by hand in T040, repeatable in 045
      _Result 2026-12-21: Docker was not running, so the migration was written by hand from eventkit's tables and claims-api's
      first migration; T040 must run `alembic check` against it. Each query compiles for PostgreSQL. The database also refuses
      facts without model and prompt version._
- [x] **T032** — Run consumer and relay; stop cleanly · files: `adjudicator/service.py`, `adjudicator/__main__.py` · test:
      `test_service.py`: ready file, stop, and the program ends if one part fails
      _Result 2026-12-21: 4 cases, also a missing setting at start. The wiring of settings, agent and store in `__main__.py`
      first runs for real in T040._
- [x] **T033** — Image and local system: `adjudication-migrate`, settings of `adjudicator` · files: `Dockerfile`, `compose.yaml` ·
      test: `tests/repo`, `docker compose build`
      _Result 2026-12-21: New repository test: a service with migrations ships them and compose runs them once before it;
      it failed for the adjudicator first. Image 220 MB. The migration applied to PostgreSQL and `alembic check` found no
      difference from `database.py`. The adjudicator also waits for a healthy ai-agent._

## Verify

- [x] **T040** — Try it once in Docker: submit samples 01 to 07, compare outcomes, saved facts and events; repeat one event; note
      the time per claim and the image size
      _Result 2026-12-21: All seven got their expected outcome and reason code; saved facts equal `facts.json` (none for 04,
      which never reached the AI agent), and each event carries the same facts and amount, keyed by claim ID, with the trace
      of the submit request. Submit to saved outcome 0.2 to 0.7 s; the adjudicator's own part 9 to 20 ms. Sample 01's event
      sent again with the same ID: `claim_already_decided`, no AI call, still one row and one event. On start it also
      decided 432 old events from earlier test runs without one failure. No private values in its logs. Image 220 MB._
- [x] **T041** — Add the slow tests of this feature to the list of 045 · files: `specs/roadmap.md`
      _Result 2026-12-21: One line for 021 in the 045 list._
- [x] **T090** — Update `README.md`, `specs/architecture.md`, `docs/gcp/03-low-level-design.md` (names of the settings)
      _Result 2026-12-21: README with settings and modules; architecture; LLD 4.6 names the settings and rule 4 says "or no
      invoice total", as in the spec._
- [x] **T091** — Every Definition-of-Done gate green: `python scripts/check.py`, `docker compose build`; record the numbers
      _Result 2026-12-21: `python scripts/check.py` passes in 3.7 s (adjudicator: 163 tests in 0.8 s); `docker compose build`
      builds all eight images; the adjudicator's is 220 MB._
- [x] **T092** — Tick the proven criteria, set the status, update `roadmap.md`, `progress.md` and `MEMORY.md`
      _Result 2026-12-21: 18 of 27 criteria ticked. Open: AC-13 (032); AC-14 to AC-17, AC-23 to AC-26 (045)._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-5 | T021 |
| AC-6 | T010, T022 |
| AC-7 | T011 |
| AC-8, AC-15, AC-16, AC-18, AC-27 | T030 |
| AC-9, AC-10, AC-12, AC-13 | T024 |
| AC-11 | T020, T024 |
| AC-14 | T030, T031; with PostgreSQL in 045 |
| AC-17 | T031; proven in 045 |
| AC-19, AC-20 | T021, T023 |
| AC-21 | T024, T030 |
| AC-22 | T020 |
| AC-23, AC-24 | T032; proven in 045 |
| AC-25 | T033, T040; repeatable in 045 |
| AC-26 | T032; proven in 045 |
