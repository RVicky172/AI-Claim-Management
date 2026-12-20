# 011 — Direct Document Upload · Tasks

**Plan:** `./plan.md`

- [x] **T010** — Contract: 503 answers, addresses only for missing files · files: `claims-api.v1.yaml` · test: `tests/repo`
      _Result 2026-12-20: Own commit, before the code._
- [x] **T020** — Settings and signing · files: `settings.py`, `storage.py` · test: `tests/test_storage.py`
      _Result 2026-12-20: Each of the five signed parts changed and left out: signature invalid every time. Cloud signing checked with a made-up IAM answer only; proof in 032._
- [x] **T021** — List what arrived, time limits, own threads · files: `storage.py`, `errors.py` · test:
      `tests/integration/test_uploads.py`
      _Result 2026-12-20: With storage hanging, 10 requests waiting and 5 shared threads, reading a claim took under 1 s and all ten got 503 in under 5 s. Works again without a restart._
- [x] **T030** — Addresses when creating, and again on request · files: `claims.py`, `routes.py`, `main.py` · test:
      `tests/integration/test_uploads.py`
      _Result 2026-12-20: Listing and signing became one method with one time limit, `missing_uploads`._
- [x] **T040** — Settings in Compose; upload every sample · files: `compose.yaml` · test: `tests/e2e/test_claims.py`
      _Result 2026-12-20: All 11 sample files arrive byte for byte. Local addresses use `127.0.0.1`: with `localhost`, programs on Windows lost 2 seconds per connection (tests 62 s, now 12 s)._
- [x] **T090** — Measure speed and image size
      _Result 2026-12-20: p95 over 50 runs with 3 documents: create 37 ms, new addresses 36 ms, read 29 ms. Image 263 MB, unchanged._
- [x] **T091** — Break important behaviour on purpose and see the tests fail; restore
      _Result 2026-12-20: 15 faults in a copy, all caught._
- [x] **T092** — Update documents, roadmap and memory; tick the proven criteria
      _Result 2026-12-20: Done._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-7, AC-8, AC-9, AC-10, AC-11 | T030 |
| AC-2, AC-3, AC-4, AC-15 | T020 |
| AC-5, AC-6 | T040 |
| AC-12, AC-13, AC-14 | T021, T030 |
| AC-16 | T010, T030 |
