# 001 — Local Platform and eventkit · Tasks

**Plan:** `./plan.md`

## Local platform

- [x] **T010** — End-to-end tests for the platform, seen failing · files: `tests/e2e/test_platform.py`
      _Result 2026-12-20: 13 tests, written together with the platform, not before it. They found two faults: Kafka announced itself as `localhost`, which Windows tries over IPv6 first, so a test failed now and then; Kafka UI was reported as started before it answered._
- [x] **T020** — Compose file, PostgreSQL init, topics, emulators, Kafka UI · files: `infra/local/`
      _Result 2026-12-20: Both faults fixed (`127.0.0.1`, health check). The emulator needs a writable working folder._
- [x] **T021** — Setup container: bucket, users, ignored password file · files: `infra/local/setup/`
      _Result 2026-12-20: Five users, random passwords. An existing file is used unchanged._
- [x] **T022** — List of differences from Google Cloud · files: `infra/local/README.md`
      _Result 2026-12-20: `infra/local/README.md`._

## eventkit

- [x] **T030** — Settings, events, logs, tracing · test: `shared/eventkit/tests/unit`
      _Result 2026-12-20: 26 unit tests. Google's token format taken from Google's own source code._
- [x] **T031** — Tables, outbox, relay · test: `test_outbox.py`
      _Result 2026-12-20: 5 tests. Events above 900 KB are refused when saved, because Kafka would refuse them for ever._
- [x] **T032** — Consumer, idempotency helper · test: `test_consumer.py`
      _Result 2026-12-20: 9 tests, including a killed process, a stopped database, a stopped Kafka and two instances._
- [x] **T033** — Failed events: store, delayed retry, command line · test: `test_failures.py`
      _Result 2026-12-20: 8 tests. `message_time` added to the identity of a failed event (D-016)._
- [x] **T034** — Contract example through the whole path, trace ID · test: `test_flow.py`
      _Result 2026-12-20: The contract example arrives unchanged, with the same trace ID in both log lines._
- [x] **T035** — Adjudicator skeleton uses eventkit; images · test: `tests/e2e/test_skeleton.py`
      _Result 2026-12-20: Image 214 MB, user 10001._

## Verify

- [x] **T090** — Measure start time, memory, image size, test time
      _Result 2026-12-20: Clean start 19.8 s, repeated start 7.1 s, image downloads not counted. Memory while idle 0.9 GB. Integration tests 106 s, fast gate 3 s. Event loop blocked for at most 16 ms while Kafka was down._
- [x] **T091** — Break important behaviour on purpose and see the tests fail; restore
      _Result 2026-12-20: Ten faults in a copy of the library: nine caught. The tenth, not pausing while polling, is covered by a second safeguard (`seek`); with both removed the test fails._
- [x] **T092** — Update documents, roadmap and memory; tick the proven criteria
      _Result 2026-12-20: Documents, roadmap and memory updated; all criteria ticked._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-6 | T020, T021, T090 |
| AC-2 to AC-5, AC-7 | T010, T020, T021 |
| AC-8 | T022 |
| AC-9 to AC-12 | T031 |
| AC-13, AC-16, AC-22, AC-24 | T032 |
| AC-14, AC-15, AC-23 | T033 |
| AC-17, AC-21 | T034 |
| AC-18 | T030 |
| AC-19, AC-20 | T035 |
