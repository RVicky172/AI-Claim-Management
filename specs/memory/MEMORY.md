# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-22)

- **Phase:** Phases 0, 1 and 2 are built. Their slow tests wait in 045.
- **Active feature:** 030 (cloud foundation, Terraform): T001 to T044 done; T045 done except the cost in Billing. Up and down tried for real, Kafka included. 000 to 005, 010 to 015 and 020 to 023 are Implemented; 002 (continuous integration) was the last.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), staff review with AI feedback (023), the website for claimants and staff, the AI pre-adjudication service (fake reader in
  use; Gemini reader built, never called for real) and the adjudicator. Every sample ends as expected locally.
- **Branch:** `main`, in a public repository since 2026-12-22 (D-039). The cloud project is in the test organization, which is mandatory (D-043); the free base and the state bucket exist there.
- **Next step:** 030 T045: the cost in Billing from 2026-12-23; then T092 closes the feature. T090 and T091 are done. **031** (continuous deployment): spec, plan and tasks written, spec and plan approved; T001 (LLD) and the spikes T002 and T003 done; T010 to T013 (`READY_PORT`: a worker is connected) done; T020 to T023 (`infra/deploy.py`) done; T030 and T031 (sign-in for GitHub) done; T040 to T043 (services, workers, migration jobs; workers not applied) done; T050 and T051 (workflows) done; T060 (`base` applied, GitHub secrets stored) done; T061 nearly done: pushed, the button stored all four images; still to see: a push that changes a service stores its image. T062 (refused sign-ins) done. T063 (up without Kafka, first deployment by GitHub, down) done. Next T064 to T067: go-ahead given, complete up started 2026-12-22 10:09 UTC, about $0.30 per hour; must be down the same day, check with `python infra/status.py`. Creating anything on Google Cloud needs the user's go-ahead each time.
- **033** (test users in the cloud, before 032): spec and plan approved, T010 to T023 (`infra/cloud_users.py`) done, not run for real; next T030, go-ahead given 2026-12-22 for when the platform of 031 is down (after T067). T030 to T032 change Google Cloud and need a go-ahead.
- **GitHub:** seven checks must pass before a pull request is merged into `main`; the owner may push directly (D-040).
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
