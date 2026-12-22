# 002 — Continuous Integration

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 0 · **Created:** 2026-12-22 · **Owner:** Platform

## Summary

Run the project's quality gate on GitHub for every proposed change, so that a mistake is found even when someone forgets
to run `python scripts/check.py`. Each service has its own workflow and is checked only when something it depends on
changes, so teams do not wait for each other. GitHub runs the same command as a developer does, on a clean Linux machine,
which also finds files that exist on only one computer.

## User Stories

- **US-1:** As a service developer, I want my change checked automatically, so that I learn about a mistake before it
  reaches `main`.
- **US-2:** As a service developer, I want only the affected services checked, so that another team's service does not
  slow me down.
- **US-3:** As a reviewer, I want to see on the pull request which services passed, so that I can review the content.
- **US-4:** As the platform team, I want a new service without a workflow to be noticed, so that nothing goes unchecked.

## Acceptance Criteria

### What runs

- [x] **AC-1:** Each folder in `services/`, and `shared/eventkit`, has its own workflow, named after the folder. One more
      workflow covers the repository checks (documents, contracts, boundaries, names). _(unit, in `tests/repo`)_
- [x] **AC-2:** Each workflow runs `python scripts/check.py <name>`, the same command as on a developer's machine. No
      check is defined only on GitHub, except the image build of AC-5. _(unit)_
- [x] **AC-3:** The checks that run are exactly those in this table. The repository checks run for every change.
      The workflow of an unaffected service says so and passes within 1 minute, without installing or building
      anything. _(unit; manual for one real run)_

      | Changed | Also checked |
      | --- | --- |
      | A folder in `services/` | That service |
      | `shared/eventkit/` | eventkit, claims-api, adjudicator |
      | `shared/contracts/` | All four services and eventkit |
      | `tests/samples/` | adjudicator, ai-pre-adjudication |
      | `scripts/check.py`, or a part that all workflows share | All |
      | Only documents, `specs/`, `infra/` or `compose.yaml` | Nothing else |

- [x] **AC-4:** When a folder in `services/` has no workflow, or a workflow does not list a shared folder its service
      uses, then `python scripts/check.py` fails and names it. _(unit)_
- [x] **AC-5:** The workflow of a service also builds its Docker image and fails if the build fails. The image is not
      stored anywhere. _(manual: one real run)_

### When it runs

- [x] **AC-6:** Workflows start for a pull request into `main` and for a push to `main`. _(unit;
      manual for one push)_
- [x] **AC-7:** When a newer commit arrives on the same pull request, the older run is cancelled. Runs
      on `main` are never cancelled. _(unit)_

### Result

- [x] **AC-8:** Given a commit with a formatting mistake in one service, then that service's workflow fails, its log
      names the failed step, and the other services are not affected. The mistake is removed afterwards. _(manual)_
- [x] **AC-9:** On the first complete run, every workflow passes on Linux. _(manual)_

- [x] **AC-13:** A pull request into `main` cannot be merged while a check has failed or is still running, and an
      unaffected service never blocks it. _(manual: one failing and one documents-only pull request)_

### Safety and cost

- [x] **AC-10:** Workflows may only read the repository. They use no secret, no Google Cloud access and no service
      account key. _(unit)_
- [x] **AC-11:** Every action from outside the repository is fixed to a full commit hash, with its version in a comment.
      _(unit)_
- [x] **AC-12:** Every job stops after at most 10 minutes. _(unit)_

## Non-Functional Requirements

- Speed: each workflow finishes within 5 minutes, measured on a real run without stored downloads.
- Cost: none. The repository is public, and GitHub's standard runners are free for public repositories.
- The new repository tests keep `python scripts/check.py` under 10 seconds.
- `docs/gcp/04-deployment-guide.md` 5.5 and its CI/CD diagram match what is built.

## Out of Scope

- Deployment, pushing images and signing in to Google Cloud (031).
- End-to-end tests, load tests and tests with faults on purpose (045, 041).
- `CODEOWNERS`, automatic dependency updates and security scanning.

## Open Questions

None. Answered by the user on 2026-12-22:

- **Q1** Integration tests do not run on GitHub yet; decided again in 045.
- **Q2** Each checked service also builds its Docker image.
- **Q3** A failed check blocks merging into `main`. Set up once every workflow has passed (AC-13).

## Changelog

- 2026-12-22 — Created.
- 2026-12-22 — Adjusted to the new public repository (D-039): no feature-branch trigger, no cost for minutes, new proposal
  for Q3.
- 2026-12-22 — Approved with the proposed answers to Q1 to Q3; AC-13 added for Q3.
- 2026-12-22 — AC-3 reworded while planning: every workflow starts, but an unaffected service is not checked. GitHub
  leaves a required check pending for ever when its workflow does not start, which would block every merge.
- 2026-12-22 — Implemented. Every criterion is proven by a fast test or a run recorded in `tasks.md`.
