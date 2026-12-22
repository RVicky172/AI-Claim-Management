# 002 — Continuous Integration · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 One shared workflow, six small ones.** `check.yml` is a reusable workflow holding every step. Each service,
`eventkit` and the repository checks have a file of about 20 lines that says when to start, which folders matter, and
whether there is an image. A local reusable workflow is taken from the same commit as its caller, so a pull request
tests its own version.

**§2 Always start, decide inside.** Folder filters (`paths:`) are the usual way to skip work, but GitHub leaves a required
check pending when its workflow never starts, and the merge stays blocked. So every workflow starts, and its first step
asks `scripts/changed.py` whether anything it depends on changed. If not, the remaining steps are skipped and the job
passes. There is one job per workflow, so the check always has the same name.

**§3 What changed.** On a pull request GitHub checks out the merge of the branch into `main`; the difference to its first
parent (`HEAD^1`) is the whole pull request, not only the last push. On `main` it is the difference to the commit before
the push. If that commit is unknown (first push, rewritten history), everything is checked: when in doubt, check.

**§4 The check.** `python scripts/check.py <name>`, with uv for Python projects or Node.js 26 for the website, the version
in its Dockerfile. Then `docker compose build <name>`, the same command as locally, for the four services. The image stays
on the runner, which is thrown away.

**§5 The gate guards the workflows.** `tests/repo/test_workflows.py` reads the workflow files as data. It holds the table
of AC-3, and it also derives what a service needs from its own files: `eventkit` in `pyproject.toml`, and the text
`shared/contracts` or `tests/samples` in its code and fast tests. A new service, or a new use of a shared folder, fails
locally before it reaches GitHub.

**§6 Blocking merges.** Last, after all six have passed once: a rule on `main` that requires the six checks. This changes a
setting of the user's repository, so it is done only after their go-ahead for that step.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `.github/workflows/check.yml` | new | Shared steps: checkout, changed?, tools, check, image |
| `.github/workflows/{claims-api,adjudicator,ai-pre-adjudication,web,eventkit,repository}.yml` | new | One per project |
| `scripts/changed.py` | new | Did anything in these folders change? Standard library only |
| `tests/repo/test_workflows.py` | new | AC-1 to AC-4, AC-6, AC-7, AC-10 to AC-12 |
| `tests/repo/test_changed.py` | new | The decision, with a small temporary Git repository |
| `scripts/draw_diagrams.py`, `docs/gcp/diagrams/22-ci-cd.svg` | modify | Remove integration tests; show the image build before merging |
| `docs/gcp/04-deployment-guide.md` 5.5 | modify | What is built now, and what 031 adds; measured times |
| `docs/shared/02-repository-and-teams.md` 6.6 | modify | Required checks; how to add a service |
| `specs/roadmap.md` (045), `specs/memory/` | modify | Integration tests on GitHub are decided in 045; decisions, learnings |

## Data Structures & Interfaces

```yaml
# .github/workflows/claims-api.yml
name: claims-api
on:
  pull_request: { branches: [main] }
  push: { branches: [main] }
permissions: { contents: read }
concurrency:  # a newer commit replaces the run of the same pull request; each commit on main keeps its own
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.sha }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
jobs:
  claims-api:
    uses: ./.github/workflows/check.yml
    with:
      name: claims-api
      folders: services/claims-api shared/eventkit shared/contracts
      image: true
```

```
check.yml inputs   name (text), folders (text; "." means always), image (true or false, default false)
check.yml adds     scripts/check.py, scripts/changed.py, .github/workflows/check.yml and the caller's own file

python scripts/changed.py <base commit> <folder> [<folder> ...]
    prints run=true or run=false for $GITHUB_OUTPUT, and the reason on stderr for the log
def affected(changed: list[str] | None, folders: list[str]) -> bool    # None: the base is unknown, so True
```

## Techniques

- **Outside actions**, each fixed to a commit hash looked up on 2026-12-22: `actions/checkout` v7.0.1, `astral-sh/setup-uv`
  v10.4.2, `actions/setup-node` v7.2.0. Nothing else: Docker with Compose is part of GitHub's Ubuntu runner.
- **Security:** `pull_request`, never `pull_request_target`, so code from a stranger's fork runs without write access.
  `contents: read` is the only permission, checkout does not keep its token, and values from GitHub reach the shell
  through environment variables, not by pasting them into commands.
- **Folder matching** compares whole path parts: `services/web` must not match `services/web-admin`.
- **PyYAML reads the key `on` as true**, so the test helper looks up both.
- `runs-on: ubuntu-24.04`, not `latest`, so the machine does not change unannounced. `timeout-minutes: 10`.
- No stored downloads (cache) at first. Add one only if a workflow takes longer than 5 minutes.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-2 | `test_workflows.py`: one file per project found by `check.py`; the command in `check.yml` | unit |
| AC-3 | `test_workflows.py`: table of folders per workflow. `test_changed.py`: changed, unchanged, similar name, unknown base. One documents-only pull request, timed | unit, manual |
| AC-4 | `test_workflows.py`: a temporary service without a workflow, and one with an unlisted folder, are named | unit |
| AC-5, AC-9 | First push to `main` runs all six | manual |
| AC-6, AC-7, AC-10, AC-11, AC-12 | `test_workflows.py`: triggers, concurrency, permissions and no `secrets.`, 40-character hashes with a version comment, timeout | unit |
| AC-8, AC-13 | One pull request with a formatting mistake: one check fails, merging is blocked; then closed and its branch deleted | manual |

The new tests read a few small files and use one temporary Git repository; expected under 1 second together.

## Risks & Mitigations

- **First run on Linux.** Everything was built on Windows: upper and lower case in file names, missing files and line
  endings can differ. All six run on the first push, and faults are fixed before merging is blocked.
- **The exact check name** for a job in a reusable workflow, probably `claims-api / check`, is not in GitHub's guide. It is
  read from the first real run, before §6 requires it. A wrong name would block every merge.
- **A dependency nobody listed.** The derived check (§5) finds the known kinds. A new kind of shared folder must be added
  to it; the top-level folder test already makes such a folder a decision.
- **Fixed hashes grow old.** Accepted; automatic updates are out of scope. They are three lines in one file.
- **Sample documents have dates that go stale.** Fast tests must not depend on today's date; if one does, it fails here
  on an unrelated day. Fix the test, do not repeat the run.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-22; AC-3 reworded and AC-13 added, see its Changelog |
| II. Test-gated delivery | ✅ | Rules about workflows are fast tests; real runs are recorded in `tasks.md` |
| III. Small dependencies | ✅ | No package. Three outside actions, development only; GitHub Actions is already in `tech-stack.md` |
| IV. Memory maintained | ✅ | One decision (always start, decide inside) and one learning |
| V. Services independent | ✅ | One workflow and one result per service |
| VI. Events never lost | – | Not touched |
| VII. AI reports, rules decide | ✅ | Only the fake reader runs |
| VIII. Local first, cost aware | ✅ | Same commands as locally; free for a public repository |
| IX. Secure and fictional | ✅ | Read-only, no secrets, fixed hashes; the names test runs on every change |
| X. Asynchronous Python | – | No service code |

## Decided by the User (2026-12-22)

- **P1** The owner may still push directly to `main`. The rule applies to pull requests and the owner may
  bypass it, because one person works here and documents are often pushed directly. The checks still run after the push.
