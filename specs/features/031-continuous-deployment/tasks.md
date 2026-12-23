# 031 — Continuous Deployment · Tasks

> **2026-12-23:** closed; only the cost shown by Billing follows in [032](../032-cloud-demo/tasks.md) T041.

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. **(ask)** = needs the user's go-ahead for that step.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred. After each task: `python scripts/check.py`. After each cloud task: `python infra/status.py`.

## Setup and spikes

- [x] **T001** — Design first: LLD 4.9 (start checks and their limits), 4.10 (the smaller role of `sa-deployer`, right by right), 4.18 (new kinds
      of resources, marked as target) · files: `docs/gcp/03-low-level-design.md` · test: `tests/repo/test_docs.py`
      **Result (2026-12-22):** 4.9, 4.10 and 4.18 written; also 4.14 (connections while two versions run) and 4.16 (`READY_PORT`). The rights
      were compared with Google's own role; T003 must still prove that they are enough. `test_terraform.py` now separates rows marked
      *target* from built ones: whoever builds one must remove the mark. Two lines of deployment guide 5.5 contradicted the plan and
      were corrected.
- [x] **T002** **(ask)** — R1, spike S1: a worker pool with a tiny public image, then a version whose start check fails. Does the old
      version keep running? Which command puts it back? Everything deleted afterwards; no Kafka, cents · files: none kept · test: answer
      written here and in plan §5
      **Result (2026-12-22):** No, not by itself. The faulty version failed its check 13 times; after 5 min 4 s Cloud Run called it deployed and
      switched to it, and `gcloud` ended with 0. With `--async`, watching `MinInstancesProvisioned` (good: `True` after about 6 s; faulty: missing)
      and `update-instance-split --to-revisions=OLD=100`, the old version was back in 12 s and had never stopped. A version that is
      created with `--no-promote` is not started, so its check does not run before the switch. A fixed version name must be new each
      time. Plan §6 and LLD 4.9 corrected.
- [x] **T003** **(ask)** — R1, spike S2: which rights `gcloud` needs to update a service, a worker and a job and to run a job, tried
      with a temporary identity; does a private service accept its predictable address in a caller's token? Everything deleted afterwards
      · files: none kept · test: list of rights compared with LLD 4.10
      **Result (2026-12-22):** The 14 rights of LLD 4.10 are enough: update and traffic of a service, update and split of a worker, update and
      execution of a job, list of versions. Refused, as wanted: delete a service, create a job, list secrets. Predictable address in the
      token: 200; without a token 403; another address in the token 401. New rights took minutes to work. Everything
      deleted; `status` shows nothing.

## Ready means connected (eventkit first, as its own change)

- [x] **T010** — Failing tests: the port opens only after every named part has reported; never without `READY_PORT`; closes at stop
      · files: `shared/eventkit/tests/test_ready.py` · AC-12
      **Result (2026-12-22):** 10 tests, failing before T011. Four mistakes made on purpose; one was not noticed at first (not waiting for the
      parts), so that test was made stricter. Windows needs 2 s to refuse a closed port, so the tests give up after 0.2 s.
- [x] **T011** — `Ready`, and a report from the consumer when Kafka has given it its place in the group for the first time · files:
      `shared/eventkit/eventkit/ready.py`, `consumer.py`, `README.md` · test: T010
      **Result (2026-12-22):** `Ready` and `EventConsumer(on_joined=…)`. `Ready` asks the database itself, so the workers report only their
      consumers (T012, T013). A place without a partition counts too. Gate for eventkit 3.6 s. The integration tests also ran
      once, by mistake: all passed.
- [x] **T012** — Adjudicator: reports both consumers (the database is asked by `Ready`); test first · files:
      `services/adjudicator/adjudicator/service.py`, `tests/test_service.py`, `README.md` · AC-12
      **Result (2026-12-22):** The port opens only after both consumers have their place; a test with a real port failed first. `__main__.py`
      did not need a change. `READY_FILE` and the log line `ready` stay as they are for the local platform. Not yet tried
      with a real Kafka (T064).
- [x] **T013** `[P]` — claims-worker: the same with its consumer and the database; test first · files:
      `services/claims-api/claims_api/worker.py`, `tests/test_worker.py`, `README.md` · AC-12
      **Result (2026-12-22):** As T012, with one consumer. Mistakes made on purpose in both workers were noticed.

## The deployment script

- [x] **T020** — Failing tests for the decisions: platform up, down or unreadable; older, same or newer commit; which version was before; an
      image that exists is not overwritten; `main` moves only forward · files: `tests/repo/test_deploy.py` · AC-5, AC-7, AC-13, AC-14
- [x] **T021** — `store` and the pure decisions · files: `infra/deploy.py` · test: T020
      **Result (2026-12-22):** Written together with T023, after all tests of T020 and T022 had failed. `store` expects the image name that
      `docker compose build` gives, and docker signed in to the image store: T051 must do that.
- [x] **T022** — Failing tests with a stand-in for `gcloud`: tables first; stop if they fail; no traffic before the start check; put
      back after a failure, API and worker together; exit codes; no project value in the output · files:
      `tests/repo/test_deploy.py` · AC-4, AC-10, AC-11, AC-12
- [x] **T023** — `deploy` and `rollback`, with `gcloud`'s own Python on Windows · files: `infra/deploy.py` · test: T022
      **Result (2026-12-22):** 44 tests in under a second, with an imitation of Cloud Run that has the faults found in T002. Nine mistakes
      made on purpose; one was not noticed (going back to a worker that no longer starts), so a test was added. Run against the real,
      empty project: `deploy` says that the platform is down and ends green. Storing, switching and putting back are not yet
      tried for real (T061, T065, T066). A rollback skips versions that never worked and versions with the same image.

## Base: sign-in for GitHub and image store

- [x] **T030** — Failing tests: condition with both numbers and `main`; exactly the rights of LLD 4.10; no key; five identities to act as;
      clean-up keeps 5 · files: `infra/terraform/base/tests/github.tftest.hcl` · AC-1, AC-2, AC-3, AC-8
      **Result (2026-12-22):** 4 runs in Terraform's tests, failing before T031, and a repository test that compares the rights with
      LLD 4.10. Six mistakes made on purpose, all noticed.
- [x] **T031** — Pool, provider, role, `sa-deployer`, clean-up rule · files: `infra/terraform/base/github.tf`, `main.tf`, `variables.tf`,
      `infra/terraform/README.md` · test: T030
      **Result (2026-12-22):** Written, not applied. The condition also checks the event: `pull_request_target` runs for a pull request but
      reports `refs/heads/main`, so the planned condition would have let it in. `terraform plan` against the real project, which only
      reads: 12 to add, 1 to change, 0 to destroy. Before T060, the two GitHub numbers must be added to `local.auto.tfvars` of `base`.

## Demo: services, workers, migrations

- [x] **T040** — Failing tests for the migration jobs and the three services: image by tag `main`; size, limits, identity, settings and
      start checks of LLD 4.9, 4.10, 4.16; who may call them; ignored fields · files: `infra/terraform/demo/tests/services.tftest.hcl`
      · AC-11, AC-16, AC-17, AC-18, AC-19
      **Result (2026-12-22):** Every value of LLD 4.9, 4.10 and 4.16 is compared. A second file, `again.tftest.hcl`, applies twice with a newer image
      in between: what runs stays.
- [x] **T041** — Images, migration jobs that run before the services, web, claims-api, ai-pre-adjudication · files:
      `infra/terraform/demo/images.tf`, `migrations.tf`, `services.tf`, `variables.tf` · test: T040
      **Result (2026-12-22):** Written, not applied. Missing images were tried against the real, empty store: planning stops and names all of them.
      `deploy.py` no longer names the versions: Terraform would have wanted to remove the name at every later `up` (AC-19). To
      check at T063, cheaply and without Kafka: deploy once, then `plan` must show no changes. Also there: the empty
      `FIREBASE_EMULATOR_URL` must not show as a change. A setting changed while the platform is up works only from the next
      deployment (LLD 4.9).
- [x] **T042** — Workers: failing test, then code: network, 120 s start check, one instance, only with Kafka, right to call
      ai-pre-adjudication · files: `infra/terraform/demo/workers.tf`, `tests/workers.tftest.hcl` · AC-12, AC-16, AC-17
      **Result (2026-12-22):** Written, not applied. The README says to look for `connected` in the log after `up` (see T002).
- [x] **T043** `[P]` — Outputs: web address, cost per hour with workers. `status` with services, workers and jobs: test, and code only if a
      gap shows · files: `infra/terraform/demo/outputs.tf`, `tests/repo/test_status.py`, `infra/status.py` · AC-20
      **Result (2026-12-22):** Complete platform: about $0.30 per hour. `status.py` already counted the workers; only a test was added.

## Workflows

- [x] **T050** — Failing tests: only `deploy.yml` may sign in; only after a passed check, a push to `main` and an affected service; one
      deployment per service at a time; the names of the seven checks unchanged; secrets only where needed · files:
      `tests/repo/test_workflows.py` · AC-2, AC-5, AC-6, AC-13
      **Result (2026-12-22):** 8 tests failed before T051; 35 in the file now, in 0.3 s. 14 mistakes made on purpose, all noticed.
- [x] **T051** — `deploy.yml`, the second job of the four services, `release.yml` with the button; workflow linter · files:
      `.github/workflows/*.yml` · test: T050 · AC-14
      **Result (2026-12-22):** Written, never run on GitHub. Deployments wait with `queue: max` (plan §7). The image is built before the sign-in, so
      code from outside never sees it. The linter actionlint 1.7.12 has two notes: the intended `$FOLDERS`, and `queue`, which it does not
      know yet but GitHub documents. **Do not push before T060:** the deploy jobs would fail at the sign-in. To check at T061: GitHub accepts
      `queue`, and no extra build record is stored.

## Real runs

- [x] **T060** **(ask)** — R2a: apply `base`, twice, second time no changes. The user stores the two GitHub secrets. Must come
      before T061, or the first push fails · AC-1, AC-3, AC-8
      **Result (2026-12-22):** Applied in 35 s: 12 added, 1 changed, 0 destroyed. Second plan: no changes. Read back from Google Cloud: the
      condition with both numbers, `main` and the event; no key on any of the six identities; `claimsDeployer` is the only project
      role of `sa-deployer`; clean-up keeps 5. `status`: nothing is running. The folder had two remotes, so the README now says to
      choose the repository first. The user stored the two GitHub secrets.
- [x] **T061** **(ask)** — R2b: commit and push. All checks pass, four images are stored, nothing is deployed, the run is green.
      A change of documents only builds nothing · AC-5, AC-6, AC-7
      **So far (2026-12-22):** First push (`c06247b`): all seven checks passed, GitHub accepted `queue`, but all four deploy jobs failed while
      building, before the sign-in: Compose on GitHub does not know `--provenance`. Corrected in `55f8759`. That push changed no service: checks
      green, four deployments skipped. Then the button for each service: all green in 72 to 97 s with the check, four images stored with the commit
      and `main`, no extra build record; each run says that the platform is down. `status`: nothing is running. The logs of the four
      runs (3,501 lines) hold no project ID, number, account address or token. The first image stored
      by a *push* came in T065. T063: a second image of a service failed at the tag `main`; corrected there.
- [x] **T062** **(ask)** — R2c: a temporary branch tries to sign in and is refused; `sa-deployer` tries to read a secret and is refused.
      The branch is deleted · AC-2, AC-3
      **Result (2026-12-22):** The button, started from a temporary branch, failed at the sign-in: "The given credential is rejected by the attribute
      condition". The same button on `main` had worked (T061). As `sa-deployer`, reading a temporary secret gave `PERMISSION_DENIED`
      for `secretmanager.versions.access`, while listing the services worked. Of 14 rights asked on the project, it holds only
      `run.services.update`: none for secrets, files, databases, logs, keys, changing rights, or creating and deleting services. A pull request
      and a fork were not tried; the same condition covers them. Branch, secret and the temporary right are deleted.
- [x] **T063** **(ask)** — R3: up without Kafka, about $0.02 per hour. Website opens; 401 and 403 as in AC-18; settings compared with the
      LLD; passwords differ from those of the last up (030 AC-9); down · AC-10, AC-16, AC-17, AC-18
      **Result (2026-12-22):** Up: 25 resources in 11 min 17 s, down 2 min 28 s, nothing left. Read back and equal to LLD 4.9, 4.10 and 4.16: size,
      limits, identity, settings, callers and start checks of the three services; both migrations ran once. Website 200; claims-api 401 without and with
      a wrong token, 200 for `/health/ready`; ai-pre-adjudication 403 without an identity (a project owner is let in, because owners hold every right).
      Planned again: no changes, also after GitHub had deployed claims-api with the button. That took 2 min 58 s from the button, with check
      and migration; the other two services kept their version. Its log holds nothing private.
      **Fault found:** the first try could not move the tag `main`: `gcloud` deletes a tag before moving it, and `sa-deployer` may not delete.
      `deploy.py` now pushes the stored image under the tag (`bd49587`); no new right was needed.
      **Moved to T064:** new passwords at every up. Nothing was kept from the earlier up to compare with, so fingerprints of today's passwords
      are in `.local/t063-password-fingerprints.json`. Not tried: a failing migration (T066), a deployment of web with its empty setting (T065).
- [x] **T064** **(ask)** — R4a: complete up, about $0.30 per hour from here; record the time; up again: no changes; passwords
      differ from the fingerprints of T063 (030 AC-9) · AC-12, AC-16, AC-17, AC-19, AC-20
      **Result (2026-12-22):** 32 resources in 29 min 49 s, Kafka alone 28 min 53 s. All five parts run the image `main`; both workers wrote
      `connected` and equal LLD 4.9, 4.10 and 4.16. Both passwords are new. Planned again: no changes. `status`: about $0.30 per hour, both workers counted.
- [x] **T065** **(ask)** — R4b: push a small change to one service; record the time from push to running; the other services were not
      restarted; plan again: no changes; search the logs of the run · AC-4, AC-9, AC-15, AC-19
      **Result (2026-12-22):** One line in the website (`d01383b`), pushed together with 033 (`c93fc49`). The new version answered 115 s after the push; all
      46 requests meanwhile were answered with 200. The other four parts kept version and start time. Planned again: no changes. The 818 lines
      of the log hold no project ID, number, account address, password or token.
- [x] **T066** — R4c, from this computer: a faulty claims-api, a faulty worker and a failing migration, each stopped or put back; a rollback with
      its time · AC-10, AC-11, AC-12, AC-14
      **Result (2026-12-22):** Requests to claims-api were answered with 200 during every trial.
      *Failing migration* (adjudicator): stopped after 104 s, no new version was made. *Worker that never connects*: put back after 265 s, the API was
      not switched. *API that does not start*: refused by its start check, API and worker put back. *Rollback* of API and worker: 65.5 s; it skipped the
      faulty versions. Before it, the button had deployed API and worker together in 4 min 10 s.
      **Faults found in `deploy.py`,** each first shown by a test, then corrected and tried again for real: (1) after a failed start check it
      reported `COULD NOT PUT BACK claims-api` although that had worked; (2) it took a faulty service version for a good one, because Cloud Run calls it
      `Ready` once it is retired, so a later rollback could have chosen it. Also learned: Cloud Run checks the start of a service only when
      it is given requests, so the worker is switched before a faulty API is noticed.
      *Trial images:* two parallel builds mixed their contents, so the first API trial was in truth a second worker fault; repeated with a clean image. Three
      faulty images of claims-api and one of adjudicator are in the store under their own tags, never as `main`; count and delete them at T067.
- [x] **T067** — R4d: down, the same day; `status` shows nothing; record times. A day later: cost in Billing, number of stored images · AC-8, AC-20
      **So far (2026-12-22):** Down: 32 resources in 11 min 44 s, `status` says that nothing is running. The platform existed from 10:09 to 11:15 UTC, so
      about $0.35 is expected. **Open, from 2026-12-23:** the cost in Billing; the number of images (claims-api had 7, so the clean-up must
      leave 5); then delete the trial images that are left: claims-api `78c0224f06a2`, `f5b58cb85bb2` and `b9097cb7db8b`, adjudicator `cf5eb1b42ee1`.
      **Result (2026-12-23):** the clean-up left at most 5 images for each service; the last two trial images are deleted. The cost follows in 032 T041.

## Verify

- [x] **T090** — Deployment guide for beginners (after a push, following it, rolling back, what to do when it fails), Terraform guide, HLD, LLD,
      service READMEs, figures 22 and 24, † removed; `specs/architecture.md`; the user reviews them · AC-21
      **Result (2026-12-23):** all written, † removed (032 T090). The user reviewed section 5.5 of the deployment guide: clear.
- [x] **T091** — Every Definition-of-Done gate green (`specs/constitution.md`), `docker compose build` included; record the numbers. Slow
      faults listed under 045.
      **Result (2026-12-23):** `check.py` 6.4 s, all eight projects pass. GitHub built all five images with `docker compose build` for `452d7ab`.
- [x] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, NFR-6 in `docs/shared/01-requirements.md`,
      `specs/memory/progress.md`, `specs/memory/MEMORY.md`.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T030, T031, T060 |
| AC-2 | T030, T031, T050, T062 |
| AC-3 | T001, T003, T030, T031, T060, T062 |
| AC-4 | T022, T023, T065 |
| AC-5 | T020, T021, T050, T051, T061 |
| AC-6 | T050, T051, T061 |
| AC-7 | T020, T021, T061 |
| AC-8 | T030, T031, T060, T067 |
| AC-9 | T065 |
| AC-10 | T022, T023, T063, T066 |
| AC-11 | T022, T023, T040, T041, T066 |
| AC-12 | T002, T010 to T013, T022, T023, T042, T064, T066 |
| AC-13 | T020, T021, T050, T051 |
| AC-14 | T020, T023, T051, T066 |
| AC-15 | T065 |
| AC-16 | T040, T041, T042, T063, T064 |
| AC-17 | T040, T041, T042, T063, T064 |
| AC-18 | T040, T041, T063 |
| AC-19 | T040, T041, T064, T065 |
| AC-20 | T043, T064, T067 |
| AC-21 | T090 |
