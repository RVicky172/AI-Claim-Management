# 032 — Google Cloud Demo · Tasks

**Plan:** `./plan.md`
**(ask)** = changes something on Google Cloud: needs the user's go-ahead. For T001 to T031 the user gave it on 2026-12-23.

## Step 1 — service by service

- [x] **T001** — Plan and apply `base`: identity of data-uploader, its rights, BigQuery, `claimsUserAdmin` **(ask)** · AC-1
      **Result (2026-12-23):** 13 added, 0 changed, 0 destroyed.
- [ ] **T002** — Complete `up`, Kafka included **(ask)** · AC-2
- [ ] **T010** — web, claims-api, ai-pre-adjudication · AC-3
- [ ] **T011** — Old passwords still work (was 033 T032); an admin creates a user, who signs in · AC-5, AC-6
- [ ] **T012** — claims-worker, adjudicator, data-uploader and its machine · AC-4
- [ ] **T013** — Samples 01 to 08 with real Gemini; rows in BigQuery · AC-7, AC-8

## Step 2 — all at once

- [x] **T020** — The choice `all` in `release.yml`, test first · files: `.github/workflows/release.yml`, `tests/repo/test_workflows.py` · AC-9
      **Result (2026-12-23):** the test failed before the change and passes after it. Not run on GitHub yet: T030.
- [ ] **T030** — Run it on GitHub while the platform is up; submit a claim afterwards **(ask)** · AC-10
- [ ] **T031** — The website in a real browser, in all three roles · AC-11

## Down

- [ ] **T040** — Down in the evening; `status`; users and BigQuery still there **(ask)** · AC-12
- [ ] **T041** — A day later: cost in Billing (also of 2026-12-22: was 030 T045 and 031 T067); number of stored images; delete the trial images named in 031 T067 **(ask)** · AC-13

## Verify

- [ ] **T090** — Deployment guide, HLD, LLD, service READMEs, `specs/architecture.md` (also what was open in 031 T090) · all
- [ ] **T091** — All gates of the Definition of Done
- [ ] **T092** — Tick ACs, close 030, 031 and 033 with this feature, `roadmap.md`, `progress.md`, `MEMORY.md`

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T001 |
| AC-2 | T002 |
| AC-3 | T010 |
| AC-4 | T012 |
| AC-5, AC-6 | T011 |
| AC-7, AC-8 | T013 |
| AC-9 | T020 |
| AC-10 | T030 |
| AC-11 | T031 |
| AC-12 | T040 |
| AC-13 | T041 |
