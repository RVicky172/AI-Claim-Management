# 003 — Local and Google Cloud Documentation · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. Each task lists files and the proving test.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (2026-12-21):** note: what was done, numbers measured,
anything surprising or deferred.

## Setup

- [x] **T001** — Record the existing modified docs index and inventory every reference to the files and diagrams that
      will move. Preserve the current worktree changes. · files: `docs/README.md`, repository-wide Markdown references
      · test: `git status --short` and `rg` inventory confirm the existing docs index is the only pre-existing edit.
      **Result (2026-12-21):** Existing user edit to `docs/README.md` is preserved. Found 44 references across 29
      Markdown files, plus 39 references inside `docs/`.

## Core

- [x] **T010** — Create the local and GCP track directories and move the environment-specific docs and GCP diagrams,
      keeping their filenames and section anchors. · files: `docs/01-gcp-account-and-cli-setup.md`,
      `docs/03-hld.md`, `docs/04-lld.md`, `docs/05-deployment-guide.md`, `docs/09-local-development.md`,
      `docs/diagrams/` → `docs/gcp/`, `docs/local/` · test: confirm each expected file exists at its new path and
      the prior paths are absent; inspect `git status --short` to ensure no files were staged.
      **Result (2026-12-21):** All five docs and 27 diagram files moved; old paths are absent and no files are staged.
      Repository fast gate passed (6.1 s).
- [x] **T020** — Add the local track index and align the local guide/platform mapping with Compose services, local
      commands and stand-in limitations. · files: `docs/local/README.md`,
      `docs/local/01-development-and-testing.md`, `infra/local/README.md` · test: manually compare service/port/stand-in
      claims and commands against `compose.yaml` and the `scripts/check.py` entry points.
      **Result (2026-12-21):** Added local reading order and mapped app/services, one-shot setup/migrations and local
      stand-ins to Compose/GCP roles. Corrected local guide destinations; two-file relative-link check and fast gate
      passed (6.1 s).
- [x] **T030** — Add the GCP track index; distinguish target cloud architecture from deployed behavior; keep the GCP
      deployment guide cloud-only and repair moved diagram links. · files: `docs/gcp/README.md`,
      `docs/gcp/01-account-and-cli-setup.md`, `docs/gcp/02-high-level-design.md`, `docs/gcp/03-low-level-design.md`,
      `docs/gcp/04-deployment-guide.md`, `docs/gcp/diagrams/README.md` · test: manually verify the cloud service,
      identity, runtime and deployment guidance against the roadmap; confirm no cloud command is run.
      **Result (2026-12-21):** Added GCP status/index, relocated HLD/LLD and cloud-only deployment guidance, repaired
      design and local cross-links, and preserved numbered section anchors. Eight track Markdown files passed relative
      link check; repository fast gate passed (6.0 s). No cloud commands run.
- [x] **T040** — Update the root docs index and service/infrastructure entry points to use the local/GCP tracks and
      cover every service, including claims-worker under claims-api. · files: `docs/README.md`, `infra/README.md`,
      `services/web/README.md`, `services/claims-api/README.md`, `services/adjudicator/README.md`,
      `services/ai-agent/README.md`, `shared/eventkit/README.md`, `README.md` · test: manually verify each listed
      service's responsibility, contract, settings and check command against its README and project configuration.
      **Result (2026-12-21):** Updated all entry points and five service/library READMEs; claims-worker is explicitly
      mapped under claims-api. Eight-file relative-link check and repository fast gate passed (5.9 s).
- [x] **T050** — Update remaining references to moved design/deployment docs and diagrams while preserving historical
      feature evidence. · files: `CLAUDE.md`, `specs/constitution.md`, `specs/testing-strategy.md`,
      `specs/architecture.md`, `docs/system/03-users-and-access.md`, `docs/system/04-failure-handling.md`,
      `infra/README.md`, relevant `specs/features/**` and `specs/memory/**` references · test: repository-wide `rg`
      confirms no current link points to a removed path.
      **Result (2026-12-21):** Updated current references in project/service docs, scripts, code comments and feature
      records; historical progress note and move-source paths remain intentional. Diagram generator wrote all 17 SVGs
      to the new path. Repository fast gate and `git diff --check` passed (5.9 s).

## Verify

- [x] **T090** — Verify Markdown links, local command accuracy, track boundaries and service coverage; fix all broken
      destinations and mark the proven acceptance criteria. · files: all changed docs and
      `specs/features/003-local-gcp-documentation/spec.md` · test: run a repository-wide relative-link check, inspect
      remaining old-path matches, and manually review AC-1 to AC-7.
      **Result (2026-12-21):** All 79 Markdown files passed relative destination and heading-anchor checks. Python
      check help and web npm scripts were confirmed; all seven ACs have evidence.
- [x] **T091** — Update the architecture reference with the established documentation layout and run the applicable
      Definition-of-Done checks without cloud actions. · files: `specs/architecture.md`,
      `specs/roadmap.md`, `specs/memory/MEMORY.md`, `specs/memory/progress.md` · test: `python scripts/check.py` and
      `docker compose build`; no integration/e2e or GCP resources.
      **Result (2026-12-21):** `python scripts/check.py` passed (6.0 s); `docker compose build` built all 8 images.
      No integration/e2e tests or cloud actions were run.
- [x] **T092** — Mark the feature implemented and record verified results. · files:
      `specs/features/003-local-gcp-documentation/spec.md`, `specs/features/003-local-gcp-documentation/tasks.md`,
      `specs/roadmap.md`, `specs/memory/MEMORY.md`, `specs/memory/progress.md` · test: confirm all seven ACs have
      evidence, feature status is Implemented, roadmap status is Done, and worktree contains no staged or committed
      changes.
      **Result (2026-12-21):** Spec and roadmap marked complete, project memory updated. No files are staged and no
      commit was created.

## Follow-up: system folder and per-track numbering

- [x] **T100** — Move the four shared system docs into `docs/system/` with sequential descriptive filenames and add an
      ordered system README. · files: `docs/system/01-requirements.md`, `docs/system/02-repository-and-teams.md`,
      `docs/system/03-users-and-access.md`, `docs/system/04-failure-handling.md`, `docs/system/` · test: verify the four new paths
      exist, old paths are absent, and the system README lists 01–04 in order.
      **Result (2026-12-21):** Four shared docs are in `docs/system/01`–`04`; the old paths are absent and the system
      index lists them consecutively.
- [x] **T110** — Rename local and GCP track docs to sequential filenames, then update both track READMEs to show the
      same order and explain stable section identifiers. · files: `docs/local/`, `docs/gcp/`, `docs/system/README.md`,
      `docs/local/README.md`, `docs/gcp/README.md` · test: verify each track's filename sequence and README list have
      no gaps or mismatches.
      **Result (2026-12-21):** System, local and GCP filenames match their README reading orders: 01–04, 01 and 01–04.
- [x] **T120** — Update links and references to renamed files across the docs index, service docs, contributor rules,
      specs, scripts and code comments. · files: repository-wide references to the renamed docs · test: search for
      obsolete paths and run repository-wide Markdown destination/anchor validation.
      **Result (2026-12-21):** Updated current links/references; 180 local Markdown links and their heading anchors
      resolve. Only append-only decision history and the original move-source task retain old path names.
- [x] **T130** — Verify the three track indexes, numbered paths and maintained section anchors; update completion
      evidence and project memory. · files: `specs/features/003-local-gcp-documentation/{spec,plan,tasks}.md`,
      `specs/roadmap.md`, `specs/memory/` · test: all AC-1–AC-9 review, link check, `python scripts/check.py`,
      `git diff --check`, no staged changes and no commit.
      **Result (2026-12-21):** AC-1–AC-9 verified; `python scripts/check.py` passed (6.1 s), `docker compose build`
      built all 8 images, `git diff --check` passed, and no files are staged. No cloud actions or commit.

## Follow-up: shared detailed design and GCP-only LLD

- [x] **T200** — Split the GCP LLD: sections 4.1–4.8 and 4.12 into `docs/system/05-detailed-design.md`; keep 4.9–4.11
      in the GCP LLD and add 4.13 Cloud Storage, 4.14 Cloud SQL, 4.15 Managed Kafka, 4.16 configuration and secrets,
      4.17 Gemini. · files: `docs/system/05-detailed-design.md`, `docs/gcp/03-low-level-design.md` · test: manual review
      that every original paragraph is in exactly one of the two documents.
      **Result (2026-12-21):** Split done by script; the Cloud SQL connection budget, signing and lifecycle text moved to
      the GCP LLD. The deployment guide now mounts `DATABASE_URL` as one secret, matching the code.
- [x] **T210** — Repoint references and indexes, update the Definition of Done and contributor rules, and verify.
      · files: `docs/README.md`, `docs/system/README.md`, `docs/gcp/README.md`, `docs/gcp/02-high-level-design.md`,
      `docs/gcp/04-deployment-guide.md`, `docs/gcp/diagrams/README.md`, service READMEs, `shared/eventkit/README.md`,
      code comments, `CLAUDE.md`, `specs/constitution.md`, `specs/testing-strategy.md`, `specs/architecture.md`
      · test: repository-wide link and anchor check, `python scripts/check.py`.
      **Result (2026-12-21):** 94 Markdown files, 0 broken links or anchors. Definition of Done now requires the doc
      updates named in `docs/README.md`. No cloud actions or commit.

## Follow-up: documentation review items

- [x] **T300** — One local address list in `infra/local/README.md#addresses`; the local guide and root README link to
      it. · test: `test_every_local_port_is_in_the_address_list`.
      **Result (2026-12-21):** Added web, claims API and AI agent rows; removed the duplicate table from the local guide.
- [x] **T310** — Glossary `docs/system/06-glossary.md`, listed in both indexes. · test: link check.
      **Result (2026-12-21):** 21 terms, each linked to its full explanation.
- [x] **T320** — Markdown link and anchor check in the fast gate. · files: `tests/repo/test_docs.py` · test: a test on
      a temporary folder proves the checker reports a missing file and a missing heading.
      **Result (2026-12-21):** Runs in the repository step (2.4 s for all repository checks).
- [x] **T330** — "On Google Cloud" section in each service README (runtime, size, network, identity, settings,
      secrets), with GCP LLD 4.9, 4.10 and 4.16 named as canonical. · test:
      `test_service_readme_identities_match_the_gcp_design`.
      **Result (2026-12-21):** Four READMEs; claims-api covers claims-worker in a second column.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T040, T120, T130 |
| AC-2 | T020, T120, T130 |
| AC-3 | T020, T120, T130 |
| AC-4 | T030, T120, T130 |
| AC-5 | T040, T120, T130 |
| AC-6 | T010, T030, T050, T120, T130 |
| AC-7 | T040, T050, T120, T130 |
| AC-8 | T100, T130 |
| AC-9 | T110, T120, T130 |
| AC-10 | T200, T210 |
