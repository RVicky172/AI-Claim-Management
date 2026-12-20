# 013 — List Claims and Download Documents · Tasks

**Plan:** `./plan.md`

- [x] **T010** — Contract: 409, 422 and 503 answers · files: `claims-api.v1.yaml` · test: `tests/repo`
      _Result 2026-12-20: Own commit, before the code._
- [x] **T020** — List own claims, page by page · files: `database.py`, `claims.py`, `routes.py` · test:
      `tests/integration/test_list.py`
      _Result 2026-12-20: 45 claims in pages of 20, also all created in the same moment: each exactly once. Three queries for 1 and for 50 claims._
- [x] **T030** — Sign a download link · files: `storage.py` · test: `tests/test_storage.py`
      _Result 2026-12-20: Changing file, version, method, time or way of showing makes the signature invalid._
- [x] **T031** — Who may open a document · files: `auth.py`, `database.py`, `claims.py`, `routes.py`, `errors.py` · test:
      `tests/integration/test_download.py`
      _Result 2026-12-20: Six kinds of staff against submitted claims and drafts. Six reasons for "not found" give the same answer._
- [x] **T040** — Open the documents of every sample · test: `tests/e2e/test_submit.py`
      _Result 2026-12-20: Every document of the seven samples that can be submitted comes back byte for byte._
- [x] **T090** — Measure speed with 10,000 claims
      _Result 2026-12-20: 1,000 extra claims of one user among 10,000, 111 pages: p95 over 50 requests is 35 ms for the first and the last page, 34 ms for a link._
- [x] **T091** — Break important behaviour on purpose and see the tests fail; restore
      _Result 2026-12-20: 16 faults in a copy, all caught. One made the list endless and the test with it; the test now gives up after 10 pages._
- [x] **T092** — Update documents, roadmap and memory; tick the proven criteria
      _Result 2026-12-20: Done._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7 | T020 |
| AC-8 | T030, T040 |
| AC-9 | T030 |
| AC-10, AC-11, AC-12, AC-13, AC-16 | T031 |
| AC-14 | T020, T031 |
| AC-15 | T010, T020, T031 |
