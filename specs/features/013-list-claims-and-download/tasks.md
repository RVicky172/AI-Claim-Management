# 013 — List Claims and Download Documents · Tasks

**Plan:** `./plan.md`

- [ ] **T010** — Contract: 409, 422 and 503 answers · files: `claims-api.v1.yaml` · test: `tests/repo`
- [ ] **T020** — List own claims, page by page · files: `database.py`, `claims.py`, `routes.py` · test:
      `tests/integration/test_list.py`
- [ ] **T030** — Sign a download link · files: `storage.py` · test: `tests/test_storage.py`
- [ ] **T031** — Who may open a document · files: `auth.py`, `database.py`, `claims.py`, `routes.py`, `errors.py` · test:
      `tests/integration/test_download.py`
- [ ] **T040** — Open the documents of every sample · test: `tests/e2e/test_submit.py`
- [ ] **T090** — Measure speed with 10,000 claims
- [ ] **T091** — Break important behaviour on purpose and see the tests fail; restore
- [ ] **T092** — Update documents, roadmap and memory; tick the proven criteria

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7 | T020 |
| AC-8 | T030, T040 |
| AC-9 | T030 |
| AC-10, AC-11, AC-12, AC-13, AC-16 | T031 |
| AC-14 | T020, T031 |
| AC-15 | T010, T020, T031 |
