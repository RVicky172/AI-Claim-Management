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
- [ ] **T011** `[P]` — Libraries and settings · files: `pyproject.toml`, `uv.lock`, `adjudicator/settings.py` · test:
      `test_settings.py`: defaults, each invalid value, missing `AI_AGENT_AUTH`

## Core

- [ ] **T020** — Form of the received event and of the facts, including the refused characters, `NaN` and private values in
      error texts · files: `adjudicator/messages.py` · test: `test_messages.py`, compared with the contracts
- [ ] **T021** — The nine rules, limits and fixed texts · files: `adjudicator/rules.py` · test: `test_rules.py`: each rule, both sides
      of each limit, several conditions at once, names
- [ ] **T022** — Samples 01 to 07 give their expected outcome · files: none beyond T010 and T021 · test: `test_samples.py`
- [ ] **T023** — The event to send, for every reason code · files: `adjudicator/messages.py` · test: `test_messages.py`
- [ ] **T024** `[P]` — Ask the AI agent: attempts, waits, 45 seconds, size limit, token, trace · files: `adjudicator/agent.py` · test:
      `test_agent.py`: every row of the table in plan §3, and the request sent

## Integration

- [ ] **T030** — Handle one claim: open, ask, keep facts, decide; logs · files: `adjudicator/adjudication.py` · test:
      `test_adjudication.py` with a store in memory: event twice, second event, stop after the facts are saved, marker words never
      in the log
- [ ] **T031** — Table, the three transactions, first migration · files: `adjudicator/database.py`, `alembic.ini`, `migrations/` ·
      test: types and lint now; real PostgreSQL by hand in T040, repeatable in 045
- [ ] **T032** — Run consumer and relay; stop cleanly · files: `adjudicator/service.py`, `adjudicator/__main__.py` · test:
      `test_service.py`: ready file, stop, and the program ends if one part fails
- [ ] **T033** — Image and local system: `adjudication-migrate`, settings of `adjudicator` · files: `Dockerfile`, `compose.yaml` ·
      test: `tests/repo`, `docker compose build`

## Verify

- [ ] **T040** — Try it once in Docker: submit samples 01 to 07, compare outcomes, saved facts and events; repeat one event; note
      the time per claim and the image size
- [ ] **T041** — Add the slow tests of this feature to the list of 045 · files: `specs/roadmap.md`
- [ ] **T090** — Update `README.md`, `specs/architecture.md`, `docs/04-lld.md` (names of the settings)
- [ ] **T091** — Every Definition-of-Done gate green: `python scripts/check.py`, `docker compose build`; record the numbers
- [ ] **T092** — Tick the proven criteria, set the status, update `roadmap.md`, `progress.md` and `MEMORY.md`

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
