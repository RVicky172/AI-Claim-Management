# 010 — Sign-in and Draft Claims · Tasks

**Plan:** `./plan.md`

- [ ] **T010** — Contract: refuse unknown fields · files: `shared/contracts/openapi/claims-api.v1.yaml` · test: `tests/repo`
- [ ] **T020** — Limits and request checks · files: `rules.py`, `claims.py` · test: `tests/test_rules.py`
- [ ] **T021** — Token, caller, permission table · files: `settings.py`, `auth.py` · test: `tests/test_auth.py`,
      `tests/integration/test_sign_in.py`
- [ ] **T022** — Errors, logs, traces, allowed websites · files: `errors.py`, `main.py` · test:
      `tests/integration/test_http.py`
- [ ] **T030** — Tables and first migration · files: `database.py`, `migrations/` · test:
      `tests/integration/test_migrations.py`
- [ ] **T031** — Create and read a draft · files: `claims.py`, `routes.py` · test: `tests/integration/test_claims.py`
- [ ] **T032** — Readiness · files: `routes.py` · test: `tests/integration/test_health.py`
- [ ] **T040** — Image, migration container, settings in Compose · test: `tests/e2e/test_claims.py`
- [ ] **T090** — Measure speed and image size
- [ ] **T091** — Break important behaviour on purpose and see the tests fail; restore
- [ ] **T092** — Update documents, roadmap and memory; tick the proven criteria

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T021 |
| AC-2, AC-13 | T030, T040 |
| AC-3, AC-5, AC-6 | T021 |
| AC-4 | T032 |
| AC-7, AC-8, AC-11, AC-12 | T031 |
| AC-9, AC-10 | T010, T020 |
| AC-14, AC-15, AC-16 | T022 |
