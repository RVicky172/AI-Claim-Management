# 000 — Monorepo Foundation · Tasks

**Plan:** `./plan.md` (approved 2026-12-20)
Legend: `[P]` = can run in parallel with the previous task. Each task lists files and the proving test.

## Tests first

- [x] **T010** — Repository checks, seen failing: structure, boundaries, contracts, names · files: `tests/repo/`
      **Result (2026-12-20):** 4 failed and 6 errors before the code existed; 21 pass now. Violation, broken-example and bad-name cases included.
- [x] **T011** — Gate test with failing and passing dummy projects · files: `tests/repo/test_check.py`
      **Result (2026-12-20):** covers pass, failure, missing program, selection and unknown name.

## Core

- [x] **T020** — The gate · files: `scripts/check.py`, `tests/requirements.txt`, `ruff.toml` · test: T011
      **Result (2026-12-20):** projects are found by folder and run in parallel. Full gate: 1.7 s cached.
- [x] **T021** — claims-api skeleton · files: `services/claims-api/` · test: `tests/unit/test_health.py`
      **Result (2026-12-20):** also checks that every endpoint is in the contract with the same `operationId`.
- [x] **T022** `[P]` — ai-agent skeleton · files: `services/ai-agent/` · test: `tests/unit/test_health.py`
      **Result (2026-12-20):** same shape as claims-api.
- [x] **T023** `[P]` — adjudicator skeleton · files: `services/adjudicator/` · test: `tests/unit/test_service.py`
      **Result (2026-12-20):** lint caught blocking file calls in async code; moved to `asyncio.to_thread`.
- [x] **T024** `[P]` — Web skeleton · files: `services/web/` · test: `src/App.test.tsx`
      **Result (2026-12-20):** Biome added for lint and format (D-011). Page opened in Chrome with no console errors.

## Integration

- [x] **T030** — Images, compose files, root `compose.yaml` · test: `docker compose up --build --wait`
      **Result (2026-12-20):** first build and start 33 s; all four healthy. claims-api also starts alone from its folder.
- [x] **T031** — Skeleton end-to-end test · files: `tests/e2e/test_skeleton.py`
      **Result (2026-12-20):** passes in about 3 s.

## Verify

- [x] **T090** — Measure start time, image size and user, gate time (AC-2, AC-7, NFR)
      **Result (2026-12-20):** claims-api 135 MB, ai-agent 135 MB, adjudicator 119 MB, web 61 MB. Users 10001 and 101. Clean copy of the
      files: gate 5 s, system start 7 s, both with warm download caches.
- [x] **T091** — Break the code on purpose for AC-4 and AC-5 and see the gate fail; restore
      **Result (2026-12-20):** cross-service import, wrong API response, web type error and ignored stop signal: each failed the gate or
      the end-to-end test by name, exit code 1. All restored.
- [x] **T092** — Update architecture, roadmap, memory; tick the proven criteria
      **Result (2026-12-20):** done.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T010, T021 to T024 |
| AC-2 | T030, T090 |
| AC-3 | T021 to T024, T031 |
| AC-4 | T011, T020, T091 |
| AC-5 | T010, T091 |
| AC-6 | T010 |
| AC-7 | T030, T090 |
| AC-8 | T010 |
