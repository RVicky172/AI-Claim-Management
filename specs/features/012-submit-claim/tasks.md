# 012 — Submit a Claim · Tasks

**Plan:** `./plan.md`

- [x] **T010** — Contract: 503 for submit, documents named in a 409 · files: `claims-api.v1.yaml` · test: `tests/repo`
      _Result 2026-12-20: Own commit, before the code._
- [x] **T020** — Compare stored files with declared ones · files: `rules.py` · test: `tests/test_rules.py`
      _Result 2026-12-20: Each declared type against seven contents._
- [x] **T021** — Facts about stored files · files: `storage.py` · test: `tests/integration/test_submit.py`
      _Result 2026-12-20: Exactly 16 bytes per file are read, also of 5 MiB. With storage hanging and 10 requests waiting, reading a claim stays under 1 s._
- [x] **T030** — Submit: status, versions, history and event in one transaction · files: `claims.py`, `database.py`,
      `routes.py`, `errors.py` · test: `tests/integration/test_submit.py`
      _Result 2026-12-20: Ten clicks at once: one history entry, one event. A crash after each of the four writes leaves an unchanged draft._
- [x] **T040** — claims-worker, also in Compose · files: `worker.py`, `compose.yaml` · test: `tests/e2e/test_submit.py`
      _Result 2026-12-20: Found on the way: images could contain old code, because uv kept an earlier build of our own package. Fixed in all Dockerfiles, with a check, in its own commit._
- [x] **T041** — Outages of Kafka and of the worker; every sample · test: `tests/e2e/test_submit.py`
      _Result 2026-12-20: Kafka stopped: 3 claims accepted, all events arrive afterwards without a restart of the worker. Worker stopped: the same. Stopping the worker while it cannot send takes 6.5 s._
- [x] **T090** — Measure speed and image size
      _Result 2026-12-20: p95 of submitting 3 documents over 30 runs: 47 ms. Image 263 MB, unchanged._
- [x] **T091** — Break important behaviour on purpose and see the tests fail; restore
      _Result 2026-12-20: 14 faults in a copy, all caught._
- [x] **T092** — Update documents, roadmap and memory; tick the proven criteria
      _Result 2026-12-20: Done._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-5, AC-7, AC-8, AC-10, AC-11 | T030 |
| AC-6 | T020, T030 |
| AC-9, AC-16 | T021 |
| AC-12, AC-13, AC-17 | T040 |
| AC-14, AC-15 | T041 |
| AC-18 | T030 |
| AC-19 | T010, T030 |
