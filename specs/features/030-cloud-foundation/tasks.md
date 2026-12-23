# 030 — Cloud Foundation · Tasks

> **2026-12-23:** closed; only the cost shown by Billing follows in [032](../032-cloud-demo/tasks.md) T041.

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. **(ask)** = needs the user's go-ahead for that step.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred.

## Setup

- [x] **T001** — Spike: a throwaway Terraform folder with the Google provider and one mocked test. Measure `fmt`, `validate`
      and `test`, first time and later, and decide what fits into the 10 seconds of the gate · files: none kept · test: the
      times recorded here
      **Result (2026-12-22):** First run after download: validate 1.3 s, tests 0.4 s; later 0.6 s and 0.4 s. All of it fits into the gate. The
      connection to Terraform's registry was reset several times over IPv6; repeating `init` helped.
- [x] **T002** — `infra/terraform/{base,demo}` with fixed Terraform and provider versions, state in a bucket whose name is given
      from outside, project without a default; lock file for Windows and Linux; ignore rules for state, plans and local
      values. Constitution 1.3.2: `infra/gcloud/` becomes `infra/terraform/` · files: `specs/constitution.md`, `infra/terraform/*/versions.tf`, `variables.tf`, `.terraform.lock.hcl`, `.gitignore` · test:
      `terraform validate`
      **Result (2026-12-22):** Provider `google` 8.12, and `random` 3.9 for passwords. Lock files hold checksums for both systems.
- [x] **T003** — `check.py` finds `infra/terraform` as the project `terraform`: format, validate, tests; downloads the provider
      only when it is missing · files: `scripts/check.py`, `tests/repo/test_check.py` · test: `python scripts/check.py terraform`
      **Result (2026-12-22):** The project `terraform` takes 2.4 to 3.0 s; the whole gate 6.2 s. `init` runs only when the provider is missing.

## Base

- [x] **T010** — Failing tests: five identities, exactly the project roles of LLD 4.10, no key resource, image store, sign-in with
      email and own registration off · files: `infra/terraform/base/tests/base.tftest.hcl` · AC-2, AC-7, AC-18
      **Result (2026-12-22):** Failed as expected (resources not declared).
- [x] **T011** — Base: APIs, identities, roles, image store, sign-in, outputs for the web service · files:
      `infra/terraform/base/main.tf`, `outputs.tf` · test: T010
      **Result (2026-12-22):** 3 tests pass. A planted `roles/owner` was caught.

## Demo

- [x] **T020** — Failing tests for the databases and secrets: settings of LLD 4.14, no backup, no protection from deletion,
      each user on its own instance, readers of each secret, password length · files:
      `infra/terraform/demo/tests/data.tftest.hcl` · AC-8, AC-9, AC-12
      **Result (2026-12-22):** Failed as expected.
- [x] **T021** — Databases, users, secrets, with passwords only in write-only arguments · files:
      `infra/terraform/demo/database.tf` · test: T020
      **Result (2026-12-22):** Tests pass, also a complete mocked apply. Planted faults (another reader, protection from deletion) were caught.
      Databases and users are left to the instance on down: PostgreSQL refuses to delete a user that owns tables.
- [x] **T022** `[P]` — Bucket: failing test, then code: LLD 4.13, web address in CORS, 30 days, soft delete off, deleted with its
      files, rights per identity · files: `infra/terraform/demo/bucket.tf`, `tests/bucket.tftest.hcl` · AC-10, AC-12
      **Result (2026-12-22):** Test passes; planted fault (bucket not deleted with files) was caught.
- [x] **T023** `[P]` — Kafka: failing test, then code: smallest cluster, four topics as in `infra/local/create-topics.sh`, and
      a switch `kafka` (default on) for the first run without it · files: `infra/terraform/demo/kafka.tf`,
      `tests/kafka.tftest.hcl` · AC-11
      **Result (2026-12-22):** Tests pass. Topics are left to the cluster, so the deletion of Kafka starts at once.
- [x] **T024** — Outputs of demo: Kafka address, cost per hour, the command for down and what it deletes · files:
      `infra/terraform/demo/outputs.tf` · test: `tests/kafka.tftest.hcl` · AC-11, AC-13
      **Result (2026-12-22):** Tests pass.

## Status and repository

- [x] **T030** — Failing tests with a stand-in for `gcloud`: on, off, unreadable, an unknown extra cluster, Kafka first, only
      reading commands · files: `tests/repo/test_status.py` · AC-17
      **Result (2026-12-22):** 9 tests, failed as expected.
- [x] **T031** — `status` · files: `infra/status.py` · test: T030
      **Result (2026-12-22):** All pass. Tried here without `gcloud`: says what to do, exit code 1. Searches `us-central1` only (AC-17 changed).
- [x] **T032** `[P]` — Repository tests: every Terraform type is in LLD 4.18; no `password` or `secret_data` argument except the
      write-only ones; no project ID, billing account, email address or state file is tracked · files:
      `tests/repo/test_terraform.py` · AC-3, AC-6, AC-20
      **Result (2026-12-22):** 8 tests. No private email address or billing account was found in the repository. They also compare the topics
      with the local ones and the list of APIs with the setup guide.
- [x] **T033** — GitHub workflow `terraform`, with the action that installs Terraform fixed to a commit; the workflow tests know the
      new project · files: `.github/workflows/terraform.yml`, `check.yml`, `tests/repo/test_workflows.py`
      **Result (2026-12-22):** Workflow linter: only the known remark on `$FOLDERS`. First real run in T040.
- [x] **T034** — Guide for the user: state bucket, base, up, down, status, what to do after an error or a lock · files:
      `infra/terraform/README.md`, `docs/gcp/01-account-and-cli-setup.md`, `docs/gcp/04-deployment-guide.md` · AC-13, AC-19
      **Result (2026-12-22):** PowerShell steps for the local files and a download on a clean copy tried; the bucket commands wait for T042.

## On GitHub and Google Cloud

- [x] **T040** **(ask)** — Commit and push; all seven workflows pass; add `terraform / check` to the merge rule · test: `gh run
      list`, the rule read back
      **Result (2026-12-22):** commit `1907cad`: all seven passed on the first run, `terraform` in 21 s. The rule now requires
      seven checks.
- [x] **T041** — **By the user:** account, project, budget alert, `gcloud` and sign-in (setup guide 1.2 to 1.5), and the Kafka limit
      (1.8). The trial starts here. Read the price page of sign-in · test: `gcloud config list`
      **Progress (2026-12-22):** `gcloud` installed and signed in; project created and in the test organization (D-043).
      It is selected, billing is linked, Gemini answered. Kafka limit in `us-central1`: 300 vCPU, 5 clusters. Budget alert set, credits
      excluded. The user has read the price page of sign-in.
- [x] **T042** **(ask)** — Create the state bucket and apply base, then apply it again: no changes · AC-1, AC-4, AC-7, AC-18
      **Result (2026-12-22):** 31 resources created. The second run changed one: Google reports a phone sign-in block that the
      code did not have. Code and test corrected; then no changes. Project roles as in LLD 4.10, no user-made keys, own
      registration refused (`ADMIN_ONLY_OPERATION`), `status`: nothing is running. Applied from a reviewed saved plan, not by typing `yes`.
- [x] **T043** **(ask)** — Up without Kafka. Check: each user connects to its own database and is refused by the other; the state
      holds no password; uploads from another address are refused by the browser rule. Costs cents · AC-3, AC-8, AC-9, AC-10
      **Result (2026-12-22):** 17 resources in 8 min 15 s, databases 7 min 50 s of it. Each user opens its own database (PostgreSQL
      16.16, 25 connections) and is refused by the other instance; no direct connection from outside. Passwords: 32
      characters, different, not in the state. Secrets and bucket rights as in LLD 4.10. The browser rule allows only the web
      address. Planned again: no changes. That passwords are new for every up is left for the next up.
- [x] **T044** **(ask)** — Up with Kafka; record the time; `status`; up again: no changes. About $0.25 per hour from here ·
      AC-4, AC-11, AC-17
      **Result (2026-12-22):** The trial allows Kafka. Cluster in 28 min 43 s, all in 28 min 56 s, added to the databases of T043. 3 vCPU,
      3 GiB, Kafka 3.7, four topics with 3 partitions and 3 copies. Planned again: no changes. `status` shows Kafka first and
      $0.25 per hour. Fault found: the output `kafka_bootstrap` had no port; corrected, with a test.
- [x] **T045** **(ask)** — Down, the same day; record the time; `status` shows nothing; down again: no changes. Record the cost
      shown by Billing a day later · AC-12, AC-14, AC-15, AC-16
      **Progress (2026-12-22):** 22 resources deleted in 7 min 37 s, Kafka 7 min 27 s of it, databases under 2 min. `status`: nothing
      is running; no Cloud SQL backup is left. Planning down again: nothing to delete. Base unchanged. No deletion failed, so AC-14 was not
      tried (feature 045). The cost shown by Billing is recorded in 032 T041.

## Verify

- [x] **T090** — HLD, LLD, guide and figures corrected to what was built and measured, † removed; the user reviews them;
      `specs/architecture.md` · AC-19
      **Result (2026-12-22):** HLD (status, costs of every service, risks, measured times), LLD (what exists, network of the databases,
      rights on the bucket), guide, figure 24, main README and `specs/architecture.md` corrected. The † that remain belong to
      031 and 041. Reviewed and approved by the user.
- [x] **T091** — Every Definition-of-Done gate green (`specs/constitution.md`), `docker compose build` included; record the
      numbers.
      **Result (2026-12-22):** `check.py` 6.2 s, all seven projects pass. `docker compose build` succeeds, 5 s with stored layers.
      Without a sign-in and without a project, Terraform stops with an error and changes nothing (AC-2). `status` answers in 3 s.
      Not proven by the real run, listed under 045: a failure halfway (AC-4, AC-5, AC-14), new passwords at the next up (AC-9).
- [x] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`,
      `specs/memory/MEMORY.md`.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T042 |
| AC-2 | T010, T011 |
| AC-3 | T021, T032, T043 |
| AC-4 | T042, T044 |
| AC-5 | T042 to T045, if a step fails |
| AC-6 | T002, T032 |
| AC-7 | T010, T011, T021, T022, T042 |
| AC-8, AC-9 | T020, T021, T043 |
| AC-10 | T022, T043 |
| AC-11 | T023, T024, T044 |
| AC-12 | T020, T022, T045 |
| AC-13 | T024, T034 |
| AC-14, AC-15, AC-16 | T045 |
| AC-17 | T030, T031, T044 |
| AC-18 | T010, T011, T042 |
| AC-19 | T034, T090 |
| AC-20 | T032 |
