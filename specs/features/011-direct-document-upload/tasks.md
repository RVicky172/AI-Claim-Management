# 011 — Direct Document Upload · Tasks

**Plan:** `./plan.md`

- [ ] **T010** — Contract: 503 answers, addresses only for missing files · files: `claims-api.v1.yaml` · test: `tests/repo`
- [ ] **T020** — Settings and signing · files: `settings.py`, `storage.py` · test: `tests/test_storage.py`
- [ ] **T021** — List what arrived, time limits, own threads · files: `storage.py`, `errors.py` · test:
      `tests/integration/test_uploads.py`
- [ ] **T030** — Addresses when creating, and again on request · files: `claims.py`, `routes.py`, `main.py` · test:
      `tests/integration/test_uploads.py`
- [ ] **T040** — Settings in Compose; upload every sample · files: `compose.yaml` · test: `tests/e2e/test_claims.py`
- [ ] **T090** — Measure speed and image size
- [ ] **T091** — Break important behaviour on purpose and see the tests fail; restore
- [ ] **T092** — Update documents, roadmap and memory; tick the proven criteria

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-7, AC-8, AC-9, AC-10, AC-11 | T030 |
| AC-2, AC-3, AC-4, AC-15 | T020 |
| AC-5, AC-6 | T040 |
| AC-12, AC-13, AC-14 | T021, T030 |
| AC-16 | T010, T030 |
