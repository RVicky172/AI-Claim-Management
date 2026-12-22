# 002 — Continuous Integration · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. Each task lists files and the proving test.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred.
**(ask)** = changes something on GitHub: do it only after the user's go-ahead for that step.

## Tests First

- [x] **T010** — Failing tests for the decision (plan §3): a changed folder, an unchanged one, `services/web` against
      `services/web-admin`, `.` for always, an unknown base commit means check; and once through the command line in a
      temporary Git repository · files: `tests/repo/test_changed.py` · test: they fail, `scripts/changed.py` is missing
      **Result (2026-12-22):** Nine tests. Failed because the script was missing. A moved file counts for both folders.
- [x] **T011** [P] — Failing tests for the workflow files (plan §5): one per project; the shared command; the folder table
      of AC-3; the derived needs of each service; triggers, concurrency, permissions, no secrets, fixed hashes, timeout.
      The AC-4 checks also run on a temporary service without a workflow and one with an unlisted folder · files:
      `tests/repo/test_workflows.py` · test: they fail, there are no workflows
      **Result (2026-12-22):** 24 tests, the table of AC-3 with one case per row. They failed without the workflows; the trigger test alone passed, because it found no files to look at. The test that every project has a workflow covers that.

## Core

- [x] **T020** — `scripts/changed.py`: `affected()` and the command line; standard library only · files:
      `scripts/changed.py` · test: T010 passes
      **Result (2026-12-22):** All nine pass.
- [x] **T021** — The shared workflow (plan §1, §2, §4): checkout, changed?, uv or Node.js 26, check, image. Look up the
      three action hashes again and write the version beside each · files: `.github/workflows/check.yml` · test: the
      command, permission, hash and timeout tests of T011
      **Result (2026-12-22):** Hashes looked up again, unchanged. The linter actionlint (run once in Docker) has one note, about the unquoted `$FOLDERS`, which is intended.
- [x] **T022** — The six small workflows · files: `.github/workflows/{claims-api,adjudicator,ai-pre-adjudication,web,
      eventkit,repository}.yml` · test: all of T011 passes; `python scripts/check.py` stays under 10 seconds
      **Result (2026-12-22):** All 33 pass. The search for shared folders first took 1.2 s, because it walked through `node_modules`; it no longer enters it.

## Documents (before the first push, so that code and documents arrive together)

- [x] **T030** — CI/CD diagram: no integration tests, image build before merging · files: `scripts/draw_diagrams.py`,
      `docs/gcp/diagrams/22-ci-cd.svg` · test: `tests/repo/test_diagrams.py`; the picture looked at
      **Result (2026-12-22):** Third box now says lint, types, fast tests, image build.
- [x] **T031** [P] — Deployment guide 5.5 (what is built, what 031 adds), repository guide 6.6 (required checks, adding a
      service), and the documents `docs/README.md` names for this change; decision D-040 (always start, decide inside);
      integration tests on GitHub added to 045 in the roadmap · files: `docs/gcp/04-deployment-guide.md`,
      `docs/shared/02-repository-and-teams.md`, `specs/memory/decisions.md`, `specs/roadmap.md` · test:
      `tests/repo/test_docs.py`
      **Result (2026-12-22):** Also removed the sentence about the feature branch from guide 5.5.

## On GitHub

- [x] **T040** **(ask)** — Commit and push to `main`. All six workflows run and pass on Linux, each within 5 minutes; fix
      what differs from Windows · files: as needed · test: `gh run list`; record the time of each and the exact check names
      Result (2026-12-22, commit `8a74690`): all six passed on the first run, no Linux differences. Times: `web` 51 s,
      `claims-api` 41 s, `ai-pre-adjudication` 34 s, `adjudicator` 32 s, `eventkit` 18 s, `repository` 16 s. The logs show
      each check ran and the four images were built. Check names: `<workflow> / check`, for example `claims-api / check`.
- [x] **T041** **(ask)** — Rule on `main`: the six checks, by the names read in T040, must pass before a pull request is
      merged; the owner may still push directly (P1) · files: none · test: the rule read back with `gh api`
      Result (2026-12-22): ruleset 30190480 "Checks must pass before merging into main" is active, requires the six checks
      and nothing else. The repository admin role may bypass it, which allows direct pushes.
- [x] **T042** **(ask)** — Two trial pull requests. One changes only a document: the unaffected services pass within 1
      minute, their logs say nothing changed, and it can be merged. One has a formatting mistake in adjudicator: only that
      check fails, the log names the step, and merging is blocked; a second commit during the run cancels the older run.
      Close both without merging and delete their branches · files: none kept · test: `gh pr checks`; record the times
      Result (2026-12-22): pull request 1 (one document): all six passed in 5 to 10 s, five logs say "nothing to check",
      mergeable. Pull request 2 (formatting mistake): only `adjudicator / check` failed, after 12 s, with
      "FAIL  adjudicator: format"; merging `BLOCKED`. The second commit cancelled the one older run that was still going
      (`repository`); the other five had already finished. Both closed without merging, branches deleted.

## Verify

- [x] **T090** — Update `specs/architecture.md` with what this feature established, and guide 5.5 with the measured times.
- [x] **T091** — Every Definition-of-Done gate green (`specs/constitution.md`), `docker compose build` included; record the
      numbers.
      Result (2026-12-22): `python scripts/check.py` 5.9 s, all six pass; the 33 new tests 0.7 s; `docker compose build`
      succeeds (all 8 images, mostly from Docker's cache; built from nothing on GitHub in T040). Integration and end-to-end tests not run.
- [x] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`,
      `specs/memory/MEMORY.md`.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2 | T011, T021, T022 |
| AC-3 | T010, T011, T020, T022, T042 |
| AC-4 | T011, T022 |
| AC-5 | T021, T040 |
| AC-6 | T011, T022, T040 |
| AC-7 | T011, T022, T042 |
| AC-8 | T042 |
| AC-9 | T040 |
| AC-10, AC-11, AC-12 | T011, T021, T022 |
| AC-13 | T041, T042 |
