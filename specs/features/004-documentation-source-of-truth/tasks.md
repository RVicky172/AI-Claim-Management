# 004 — Documentation Source of Truth · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. Each task lists files and the proving test.
For documentation work, tests are manual checks or link validation; no application test is added.

## Audit

- [x] **T001** — Audit the current canonical sources and identify any conflicting or unclear references. · files:
      `docs/README.md`, `docs/{system,local,gcp}/README.md`, service READMEs, `shared/contracts/README.md`,
      `shared/eventkit/README.md`, `infra/local/README.md`, `compose.yaml` · test: compare the proposed topic map with
      those sources; record gaps for AC-1 to AC-4 before editing.
      **Result (2026-12-21):** Existing indexes linked the tracks, contracts and service READMEs, and the change table
      covered five update types, but there was no explicit canonical-source map. `compose.yaml` is the runtime
      configuration authority; `infra/local/README.md` explains stand-ins. No conflicting schema or service ownership
      was found. Fast gate passed (6.0 s).

## Core

- [x] **T010** — Add a source-of-truth map to the documentation landing page, covering system guidance, contracts,
      service details, local runtime, and GCP architecture/deployment; align its change-to-doc table. · files:
      `docs/README.md` · test: manually verify at least five topics each point to one canonical location and at least
      four change types point to the documents to update (AC-1, AC-4).
      **Result (2026-12-21):** Added six canonical topic rows and six change-to-document rows. All required topics
      were present; manual source-map checks and the fast gate passed (6.0 s).
- [x] **T020** — Align only directly conflicting or unclear references found during the audit; preserve service
      boundaries and link exact schemas to `shared/contracts/`. Confirm claims-worker remains under claims-api. · files:
      affected track indexes, service READMEs, `shared/contracts/README.md`, `shared/eventkit/README.md`,
      `infra/local/README.md`, `specs/architecture.md` · test: manually verify the map against all four services and
      eventkit, and confirm schema links and claims-worker ownership (AC-2, AC-3, AC-4).
      **Result (2026-12-21):** Verified all four service READMEs, eventkit, contracts and track indexes. Claims-worker
      remains documented under claims-api; exact schemas resolve to `shared/contracts/`; no conflicting descriptions
      required edits. Fast gate passed (5.8 s).

## Verify

- [x] **T030** — Validate repository-wide Markdown destinations and heading anchors; fix any links broken by this
      change. · files: changed Markdown files · test: temporary repository-wide Markdown link/anchor check; all local
      destinations resolve (AC-5).
      **Result (2026-12-21):** All 197 local Markdown links across 93 files resolved, including heading anchors.
- [x] **T090** — Run every Definition-of-Done gate and check whitespace. · files: all changed docs and specs · test:
      `python scripts/check.py`, `docker compose build`, `git diff --check`.
      **Result (2026-12-21):** `python scripts/check.py` passed (5.8 s), all 8 Compose images built, and
      `git diff --check` passed.
- [x] **T091** — Record AC evidence, mark the feature complete, update roadmap and project memory, and confirm no
      staged changes or commit. · files: `specs/features/004-documentation-source-of-truth/{spec,plan,tasks}.md`,
      `specs/roadmap.md`, `specs/memory/{MEMORY,progress}.md` · test: verify every checked AC has evidence, roadmap
      and memory match, and `git diff --cached --quiet` succeeds.
      **Result (2026-12-21):** All five ACs have evidence; spec and roadmap are Implemented/Done. Memory updated;
      no staged changes or commit.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T001, T010, T030 |
| AC-2 | T001, T020, T030 |
| AC-3 | T001, T020, T030 |
| AC-4 | T001, T010, T020 |
| AC-5 | T020, T030, T090, T091 |
