# 012 — Submit a Claim · Tasks

**Plan:** `./plan.md`

- [ ] **T010** — Contract: 503 for submit, documents named in a 409 · files: `claims-api.v1.yaml` · test: `tests/repo`
- [ ] **T020** — Compare stored files with declared ones · files: `rules.py` · test: `tests/test_rules.py`
- [ ] **T021** — Facts about stored files · files: `storage.py` · test: `tests/integration/test_submit.py`
- [ ] **T030** — Submit: status, versions, history and event in one transaction · files: `claims.py`, `database.py`,
      `routes.py`, `errors.py` · test: `tests/integration/test_submit.py`
- [ ] **T040** — claims-worker, also in Compose · files: `worker.py`, `compose.yaml` · test: `tests/e2e/test_submit.py`
- [ ] **T041** — Outages of Kafka and of the worker; every sample · test: `tests/e2e/test_submit.py`
- [ ] **T090** — Measure speed and image size
- [ ] **T091** — Break important behaviour on purpose and see the tests fail; restore
- [ ] **T092** — Update documents, roadmap and memory; tick the proven criteria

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
