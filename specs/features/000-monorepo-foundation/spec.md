# 000 — Monorepo Foundation

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 0 · **Created:** 2026-12-20 · **Owner:** Platform

## Summary

Create the working repository structure: an empty but running skeleton for each service and one command that checks
them. Afterwards each team can build its service without waiting for the others. No claim features are included.

## User Stories

- **US-1:** As a service developer, I want to run and test only my service, so that other teams cannot block me.
- **US-2:** As any contributor, I want one command that says whether my change is acceptable.
- **US-3:** As a newcomer, I want to start the system from a clean clone with Docker alone.

## Acceptance Criteria

- [x] **AC-1:** Given the repository, then `claims-api`, `adjudicator` and `ai-agent` each have their own
      `pyproject.toml`, `uv.lock`, `Dockerfile`, `compose.yaml`, `README.md`, `CLAUDE.md`, `src/` and `tests/`, and
      `services/web` has its own `package.json`, lockfile and `Dockerfile`. _(unit: structure test)_
- [x] **AC-2:** When `docker compose up --build` runs on a clean clone, then all four services report healthy within
      3 minutes, not counting downloads. _(manual measurement)_
- [x] **AC-3:** `GET /health/live` returns 200 from claims-api and ai-agent, and the web page shows its title. The
      adjudicator skeleton starts, logs `ready` in JSON, and stops within 10 seconds of a stop signal. _(integration)_
- [x] **AC-4:** `python scripts/check.py` runs lint, format check, types, unit and contract tests for every service,
      exits non-zero if any fails, and names the service that failed. `python scripts/check.py claims-api` checks only
      that one. It works in PowerShell and Bash. _(integration)_
- [x] **AC-5:** The gate fails if one service imports another. _(unit, proven by a deliberate violation)_
- [x] **AC-6:** The gate fails if a file in `shared/contracts/` is invalid or an example does not match its schema. _(unit)_
- [x] **AC-7:** Each image runs as a non-root user and is under 300 MB. _(manual measurement)_
- [x] **AC-8:** The gate fails if a sample or example uses a provider name that does not start with `Sample `. _(unit)_

## Non-Functional Requirements

- The gate finishes in under 60 seconds on the developer's machine once dependencies are cached.
- No Google account or internet service is needed at run time.

## Out of Scope

Kafka, databases, emulators and `eventkit` (001), GitHub Actions (002), any claim endpoint (010).

## Open Questions

None. Answered by the user on 2026-12-20:

- **Q1** The earlier uploader is deleted, with a backup outside the repository (D-009).
- **Q2** `NEEDS_REVIEW` is accepted (D-010).
- **Q3** USD, 180 days and $1,000 are accepted (D-010).

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved. Uploader removal was done ahead of this feature, so AC-8 now checks sample naming instead.
- 2026-12-20 — Implemented. Evidence in `tasks.md`.
- 2026-12-20 — Folders renamed by D-017. Paths in this feature were updated where the file still exists; its Compose
  files per service, `src/` folders, `--unit` and `CLAUDE.md` per service no longer do.
