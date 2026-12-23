# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-23)

- **Phase:** Phases 0, 1, 2 and 2.5 are built. Their slow tests wait in 045. Phase 3 is one feature: **032** (D-055), active. Phase 4 is the demo, **035** (D-057): spec and plan approved, T010 closed (click-through worked; the user skipped the remaining samples and a new user, so AC-2 stays open), T011 done (guide corrected), demo held on 2026-12-23 and platform taken down (AC-3); open: AC-1, AC-2, AC-4 at a next demo; guide `docs/gcp/08-demo-guide.md`.
- **NOTHING RUNS on Google Cloud since 2026-12-23 09:03 UTC** (035 T031). Kept: users, BigQuery results, images, identities, Terraform state; cents a month. Up again (about 30 minutes)
  or anything deleted there only after asking the user.
- **032:** step 1 (service by service) and step 2 (button `release` with `all`) done. **Open:** Gemini. The form is repaired (prompt version v2), but Google answers 403
  `Access requires an eligible paid billing account in a supported region`; the user decides. For the demo of 2026-12-23 the user
  chose the fake reader: `ai_provider = "fake"` in the ignored `infra/terraform/demo/local.auto.tfvars`. Remove that line to return to Gemini. Then T013 again, T041 (cost, images), T090 to T092, which also close 030, 031 and 033.
- **Exists:** all services, locally and on Google Cloud; five cloud users, passwords in `.local/cloud-users.json`; one virtual machine, only for data-uploader, which
  listens to Kafka and triggers AI pre-adjudication on Cloud Run. All Google Cloud services with figures: `docs/gcp/07-services-and-workflows.md`.
- **Documents still to update (T090):** the marks *not applied yet* and "nothing is deployed" in `docs/gcp/`, `docs/systems/`, `infra/` and the service READMEs.
- **Branch:** `main`, in a public repository since 2026-12-22 (D-039). The cloud project is in the test organization, which is mandatory (D-043).
- **GitHub:** seven checks must pass before a pull request is merged into `main`; the owner may push directly (D-040). `data-uploader / check` is not among them yet: add it after the first push.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
