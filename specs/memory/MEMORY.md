# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-22)

- **Phase:** Phases 0, 1 and 2 are built. Their slow tests wait in 045. **Phase 2.5 has priority** (user, 2026-12-22).
- **Active feature:** none. 024 (AI pre-adjudication started by an event, service `data-uploader`, results in BigQuery) is Implemented locally; its Terraform is tested with
  mocks only (D-051). **Next: 044** (admin page: users, roles, failed events and replay): write its spec, then stop for review. Then 034 (024 on Google Cloud). **No `up` on
  Google Cloud before 034**, which needs the user's go-ahead, starts with `base`, and first tries what the machine can reach without a public address.
- **Also open:** 030 (cloud foundation, Terraform): T001 to T044 done; T045 done except the cost in Billing. Up and down tried for real, Kafka included. 000 to 005, 010 to 015 and 020 to 024 are Implemented.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), staff review with AI feedback (023), the website for claimants and staff, the AI pre-adjudication service (fake reader in
  use; Gemini reader built, never called for real), `data-uploader` (024) and the adjudicator. Only claimants create claims (D-050). Every sample ends as expected locally.
- **Branch:** `main`, in a public repository since 2026-12-22 (D-039). The cloud project is in the test organization, which is mandatory (D-043); the free base and the state bucket exist there.
- **Next step in Phase 3, after 2.5 or when the cloud is up:** 030 T045: the cost in Billing from 2026-12-23; then T092 closes the feature. T090 and T091 are done. **031** (continuous deployment): spec, plan and tasks written, spec and plan approved; T001 (LLD) and the spikes T002 and T003 done; T010 to T013 (`READY_PORT`: a worker is connected) done; T020 to T023 (`infra/deploy.py`) done; T030 and T031 (sign-in for GitHub) done; T040 to T043 (services, workers, migration jobs; workers) done; T050 and T051 (workflows) done; T060 (`base` applied, GitHub secrets stored) done; T061 done. T062 (refused sign-ins) done. T063 (up without Kafka, first deployment by GitHub, down) done. T064 to T066 (complete up, push to live in 115 s, faulty versions, rollback in 65.5 s) done. T067: the complete platform went down on 2026-12-22 at 11:15 UTC; open from 2026-12-23: cost in Billing, number of images, delete the trial images. Then T090 (documents). Creating anything on Google Cloud needs the user's go-ahead each time.
- **033** (test users in the cloud, before 032): spec and plan approved, T010 to T023 (`infra/cloud_users.py`), T030 and T031 (real runs, sign-in on the website) done; the five users exist, passwords in `.local/cloud-users.json`. T090 (documents) and T091 (all gates) done. Next T032 (same passwords still work) at the next up, then T092.
- **GitHub:** seven checks must pass before a pull request is merged into `main`; the owner may push directly (D-040). `data-uploader / check` is not among them yet: add it after the first push.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
