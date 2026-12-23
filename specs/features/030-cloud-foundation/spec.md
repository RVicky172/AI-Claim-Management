# 030 — Cloud Foundation

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 3 · **Created:** 2026-12-22 · **Owner:** Platform

## Summary

Infrastructure as code that builds the platform's Google Cloud infrastructure for a demo and removes it completely
afterwards. A base that costs nothing is made once: identities, image store, sign-in. **Up** (`terraform apply`) then creates
everything that is billed or holds data, and **down** (`terraform destroy`) deletes all of it, with its data. Between demos
nothing runs. Documents and figures explain which Google Cloud services are used and why. No service is deployed here;
that is feature 031.

## User Stories

- **US-1:** As the platform team, I want the cloud resources described as code, so that the setup can be repeated and
  reviewed.
- **US-2:** As the project owner, I want to see and confirm what will change before it changes, so that nothing is
  created, billed or deleted by surprise.
- **US-3:** As the presenter, I want one command that builds everything and one that removes everything, so that I pay
  only for the hours I use.
- **US-4:** As the project owner, I want to ask at any time what is running and costing money, so that nothing is
  forgotten.
- **US-5:** As a learner, I want to see which Google Cloud services are used, why, and how they fit together, so that I
  understand the design and not only the commands.

## Acceptance Criteria

The base, up and down are Terraform commands; `status` is a small program. "Unit" means a fast test that needs no Google
account. "Manual" means the real run of Q1, with its result recorded in `tasks.md`.

### Safe to run

- [x] **AC-1:** Before anything changes, the user sees every resource that will be created, changed or deleted. It continues
      only after the user types `yes`. _(manual)_
- [x] **AC-2:** Given no project is chosen or nobody is signed in, then nothing is changed. The project has no default value.
      _(unit; manual)_
- [x] **AC-3:** Passwords, and addresses that contain them, are not shown, not in Terraform's state and not in a file of the
      repository. _(unit; manual: the state is searched)_
- [ ] **AC-4:** Repeating base or up changes nothing. After a failure halfway, repeating it completes the rest. _(manual)_
- [ ] **AC-5:** When a step fails, the command ends with an error and names the resource. _(manual, if it occurs)_
- [x] **AC-6:** The project ID, billing account, account email address and Terraform's state are not in the repository, which
      is public. _(unit)_

### Base and data

- [x] **AC-7:** The base holds one image store and one identity per service, as in LLD 4.10. After up, each identity has
      exactly the roles listed there, on the single resource where the LLD says so, and no key exists for any of them.
      The right to call ai-pre-adjudication is given in 031, because that service must exist first. _(unit; manual)_
- [x] **AC-8:** After up, `claims` and `adjudication` each have their own PostgreSQL 16 instance as in LLD 4.14, with one
      user. The user of one is refused by the other. _(unit; manual)_
- [x] **AC-9:** Each `DATABASE_URL` is a secret that only the identities listed in LLD 4.10 can read. Passwords are
      random, at least 24 characters long, and new for every up. _(unit; manual)_
- [x] **AC-10:** The document bucket is as in LLD 4.13: no public access, files deleted after 30 days, and browser uploads
      allowed only from the address of the web service. _(unit; manual)_

### Up and down

- [x] **AC-11:** Up creates the databases, secrets, bucket, and the Kafka cluster with the four topics of LLD 4.15, 3
      partitions each. It ends by showing the cost per hour and the command that removes everything. _(unit; manual)_
- [x] **AC-12:** After the `yes`, down starts deleting at once, without waiting for unread events. Kafka waits for no
      other part. No backup and no deleted file is kept. _(unit: nothing is protected from deletion; manual)_
- [x] **AC-13:** The guide and the final text of up say that down deletes all claims, documents and outcomes, and that they
      cannot be brought back. _(unit)_
- [ ] **AC-14:** When one deletion fails, the others are still done and the command ends with an error. Repeating down
      deletes the rest. This also holds after an up that stopped halfway. _(manual)_
- [x] **AC-15:** After down, `status` finds no Kafka cluster, database, Cloud Run part, secret or document bucket of the
      platform. Only the base stays, and none of it runs. _(manual)_
- [x] **AC-16:** Down when everything is down succeeds and changes nothing. _(manual)_
- [x] **AC-17:** `status` changes nothing and answers within 30 seconds: every Kafka cluster, database and Cloud Run part
      in the project and region, also ones that Terraform did not create, since when each exists, and the estimated cost per hour.
      If Kafka is on, that is the first line. If something cannot be read, it says so and never reports it as off.
      _(unit; manual)_

### Sign-in and documents

- [x] **AC-18:** Sign-in with email and password is on, and nobody can create an account on their own. The two public
      values that the web service needs are shown. _(unit; manual)_
- [x] **AC-19:** The HLD lists every Google Cloud service used, its job, why it was chosen, what was rejected and what
      it costs, with a figure. A second figure shows what exists before, during and after a demo. The LLD lists each
      resource, its settings and what creates and deletes it. _(manual: reviewed by the user)_
- [x] **AC-20:** A fast test fails when a kind of resource in the code is missing from the LLD list. _(unit)_

## Non-Functional Requirements

- Cost: the real run stays under $2. Between demos the cost is under $1 a month (NFR-9 allows $10).
- Speed: `up` within 45 minutes; `down` within 30 minutes. Both are measured in the real run.
- The commands work the same on Windows and Linux.
- The new tests keep `python scripts/check.py` under 10 seconds.
- New tool: Terraform. Up and down need no other program; `status` also needs `gcloud`.
- Deployment guide 5.3 and 5.6, the HLD, the LLD and `infra/README.md` match what is built.

## Out of Scope

- Deploying services, database migrations and image uploads (031, which adds them to `up`).
- Keeping the platform or its data between demos. Planned later with its own budget (backlog).
- Creating the Google account, the project, the budget alert and the store for Terraform's state. The owner does this once, by hand, with
  the [setup guide](../../../docs/gcp/01-account-and-cli-setup.md).
- A claim through the cloud, real Gemini calls and the measured cost of a full demo (032).
- Kafka on a virtual machine. It is planned only if the trial refuses Managed Kafka (guide 5.7).
- Deleting the whole project: one command by hand (guide 5.9). Dashboard and alerts (043).

## Open Questions

None. Answered by the user on 2026-12-22:

- **Q1** The feature ends with a real run on Google Cloud, with a go-ahead for each step.
- **Q2** The keyless GitHub sign-in and `sa-deployer` belong to 031.
- **Q3** No longer needed: `down` never waits for events (Q4).
- **Q4** `down` deletes Kafka as soon as it is asked, and the whole infrastructure with it, so that nothing runs between
  demos. Keeping it running gets its own budget and plan later. Nothing is deleted on a timer.
- **Q5** 030 prepares sign-in; the test users come in 032.

## Changelog

- 2026-12-22 — Created.
- 2026-12-22 — Approved with the answers to Q1 to Q5. Q4 changed the design: `down` removes everything including the data,
  instead of stopping the database and waiting for events. AC-11 to AC-17 rewritten; AC-18 added for Q5.
- 2026-12-22 — AC-19, AC-20 and US-5 added: the user asked for documentation and figures of the services and the reasons.
- 2026-12-22 — Terraform in place of `gcloud` scripts, asked for by the user (D-042). Bucket and secrets now belong to up and
  down. Each database gets its own instance (AC-8). AC-1 to AC-5 and AC-11 to AC-16 reworded: `terraform apply` and
  `destroy` do what the scripts would have done themselves.
- 2026-12-22 — AC-17: Kafka and Cloud Run are searched in `us-central1` only. Google documents no way to list Kafka clusters of
  all regions at once, and the project uses no other region.
- 2026-12-23 — Implemented. AC-4, AC-5 and AC-14 stay open for feature 045: no step failed by itself. Once `up` was killed from outside; repeating it was then not enough, parts had to
  be imported first (learnings). AC-11: seven topics since 024 and 044. AC-17 had a fault: `status` hung when `gcloud` did not answer; repaired, with a test. The cost in Billing: 032 AC-13.
