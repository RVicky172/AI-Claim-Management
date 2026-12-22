# 002 — Continuous Integration

**Status:** Draft <!-- Draft | Approved | In Progress | Implemented | Superseded -->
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

- [ ] **AC-1:** Each folder in `services/`, and `shared/eventkit`, has its own workflow, named after the folder. One more
      workflow covers the repository checks (documents, contracts, boundaries, names). _(unit, in `tests/repo`)_
- [ ] **AC-2:** Each workflow runs `python scripts/check.py <name>`, the same command as on a developer's machine. No
      check is defined only on GitHub, except the image build of AC-5. _(unit)_
- [ ] **AC-3:** The workflows that start are exactly those in this table. The repository workflow starts for every
      change. _(unit for the folders each workflow lists; manual for one real run)_

      | Changed | Also starts |
      | --- | --- |
      | A folder in `services/` | That service |
      | `shared/eventkit/` | eventkit, claims-api, adjudicator |
      | `shared/contracts/` | All four services and eventkit |
      | `tests/samples/` | adjudicator, ai-pre-adjudication |
      | `scripts/check.py`, or a workflow part that all share | All |
      | Only documents, `specs/`, `infra/` or `compose.yaml` | Nothing else |

- [ ] **AC-4:** When a folder in `services/` has no workflow, or a workflow does not list a shared folder its service
      uses, then `python scripts/check.py` fails and names it. _(unit)_
- [ ] **AC-5:** The workflow of a service also builds its Docker image and fails if the build fails. The image is not
      stored anywhere. _(manual: one real run)_

### When it runs

- [ ] **AC-6:** Workflows start for a pull request into `main` and for a push to `main`. Until the redesign branch is
      merged, they also start for a push to `feature/claims-reimbursement-gcp-redesign`. _(unit; manual for one push)_
- [ ] **AC-7:** When a newer commit arrives on the same pull request or feature branch, the older run is cancelled. Runs
      on `main` are never cancelled. _(unit)_

### Result

- [ ] **AC-8:** Given a commit with a formatting mistake in one service, then that service's workflow fails, its log
      names the failed step, and the other services are not affected. The mistake is removed afterwards. _(manual)_
- [ ] **AC-9:** On the first complete run, every workflow passes on Linux. _(manual)_

### Safety and cost

- [ ] **AC-10:** Workflows may only read the repository. They use no secret, no Google Cloud access and no service
      account key. _(unit)_
- [ ] **AC-11:** Every action from outside the repository is fixed to a full commit hash, with its version in a comment.
      _(unit)_
- [ ] **AC-12:** Every job stops after at most 10 minutes. _(unit)_

## Non-Functional Requirements

- Speed: each workflow finishes within 5 minutes, measured on a real run without stored downloads.
- Cost: the repository is private, so runs use the account's included GitHub Actions minutes. The minutes of one change
  to a single service, and of one change to all, are measured and written in the deployment guide.
- The new repository tests keep `python scripts/check.py` under 10 seconds.
- `docs/gcp/04-deployment-guide.md` 5.5 and its CI/CD diagram match what is built.

## Out of Scope

- Deployment, pushing images and signing in to Google Cloud (031).
- End-to-end tests, load tests and tests with faults on purpose (045, 041).
- `CODEOWNERS`, automatic dependency updates and security scanning.

## Open Questions

- **Q1** [NEEDS CLARIFICATION] Should GitHub also run the integration tests (real Kafka and PostgreSQL)? The CI/CD
  diagram shows them, but the project rule leaves every test over 10 seconds to feature 045.
  _Proposed:_ No. Follow the rule, correct the diagram, and decide again in 045.
- **Q2** [NEEDS CLARIFICATION] Should each run build the Docker image (AC-5)? It finds mistakes the fast checks cannot,
  but uses more minutes. _Proposed:_ Yes, only for the services that are checked.
- **Q3** [NEEDS CLARIFICATION] Must a failed check block merging? That is a repository setting only the owner account can
  change, and GitHub offers it for private repositories only on paid plans. _Proposed:_ No. The result is shown on the
  pull request, and the team agrees not to merge a failed one.

## Changelog

- 2026-12-22 — Created.
