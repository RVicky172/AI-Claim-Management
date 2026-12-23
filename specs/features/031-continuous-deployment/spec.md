# 031 — Continuous Deployment

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 3 · **Created:** 2026-12-22 · **Owner:** Platform

## Summary

The services run on Google Cloud for the first time, and a change on `main` gets there without anybody copying images or
typing deployment commands. GitHub signs in to Google Cloud without a stored key. Each service is built, checked, deployed and
rolled back alone. The platform exists only during a demo (D-041), so there are two situations: while it is **down**, a change is
only built and stored; while it is **up**, it is also deployed. **Up** starts the services from the stored images, and **down**
removes them with everything else.

## User Stories

- **US-1:** As a developer, I want a change that passed its checks to be built and deployed by itself, so that what runs is always
  what is in the repository.
- **US-2:** As the project owner, I want GitHub to deploy without a stored key and with few rights, so that a leak or a stranger's
  pull request cannot reach the cloud project.
- **US-3:** As a service team, I want to deploy and roll back my service alone, so that other teams are not affected (NFR-6).
- **US-4:** As the presenter, I want `up` to end with a complete running platform, and `down` to leave nothing running.
- **US-5:** As a developer, I want a faulty version to be stopped before users reach it, and to return to the version before it.

## Acceptance Criteria

"Unit" means a fast test that needs no Google account. "Manual" means a real run on GitHub or Google Cloud, with its result
recorded in `tasks.md`. The five **parts** are web, claims-api, claims-worker, adjudicator and ai-pre-adjudication; claims-api and
claims-worker use one image and are released together.

### Sign-in without a key

- [x] **AC-1:** GitHub signs in to Google Cloud with a token that is valid for at most 1 hour. No service account key exists, in
      Google Cloud, in GitHub or in the repository. _(unit; manual)_
- [x] **AC-2:** Only a workflow of exactly this repository, running for `main`, can sign in. A run for a pull request, another branch
      or a fork is refused by Google. _(unit: the condition; manual: one refused try from another branch)_
- [x] **AC-3:** The identity used by GitHub has only the rights listed for `sa-deployer` in LLD 4.10. It cannot read a secret's value,
      a document or a database, and cannot change rights or create keys. _(unit; manual: one refused try)_
- [x] **AC-4:** The public logs of the workflows show no password, token, project ID, project number or account email address.
      _(manual: the logs of one complete run are searched)_

### Build

- [x] **AC-5:** After a push to `main` that affects a service, its image is stored under the commit it was built from, only after all
      checks of that service passed. A stored image is never overwritten. _(unit; manual)_
- [x] **AC-6:** Services that the change does not affect are neither built nor deployed. _(unit; manual)_
- [x] **AC-7:** While the platform is down, the run ends green after storing the image, and says that nothing was deployed. It creates
      nothing that is billed by the hour. _(unit; manual)_
- [x] **AC-8:** At most 5 images are kept for each service, and the image that is running is never deleted. _(unit; manual)_

### Deploy

- [x] **AC-9:** While the platform is up, an affected service runs the new version within 10 minutes after the push, checks included.
      _(manual measurement)_
- [x] **AC-10:** Each deployment of claims-api or adjudicator first updates the tables of its own database. If that fails, the new version
      is not deployed and the running version continues. _(unit: the order; manual)_
- [x] **AC-11:** A new version of web, claims-api or ai-pre-adjudication gets no user requests until its health check has answered. If it
      does not answer within 60 seconds, the run fails and the old version keeps all requests. _(unit; manual: one faulty version)_
- [x] **AC-12:** A new version of claims-worker or adjudicator counts as deployed only when it reports, within 2 minutes, that it is
      connected to Kafka and its database. Otherwise the run fails and the version before it is started again. _(unit; manual)_
- [x] **AC-13:** Two pushes shortly after each other never deploy the same service at the same time, and the newer version is the one
      that runs in the end. _(unit)_
- [x] **AC-14:** One command, or one button on GitHub, returns one service to its previous version within 2 minutes. Tables are not
      changed back; so a change of tables must work with the version before it. _(manual measurement)_
- [x] **AC-15:** Deploying, stopping or rolling back one service does not restart another. _(manual: start times are compared)_

### Up and down

- [x] **AC-16:** `up` on an empty project ends with all five parts running, with the newest stored image of each and up-to-date tables,
      within 45 minutes. If an image is missing, it says which one before anything billed is created. _(unit; manual measurement)_
- [x] **AC-17:** Each part has the size, limits, identity, settings and network of LLD 4.9, 4.10 and 4.16. _(unit; manual)_
- [x] **AC-18:** After `up`, the website opens at its public address; claims-api refuses a request without a sign-in (401);
      ai-pre-adjudication refuses everybody except data-uploader's identity (403). _(manual)_
- [x] **AC-19:** Running `up` again without a change changes nothing, also after GitHub has deployed a newer version. It never
      puts an older version back. _(unit; manual)_
- [x] **AC-20:** `down` also removes all services, workers and jobs. `python infra/status.py` then says that nothing is running. It
      counts the running workers in the cost per hour while the platform is up. _(unit; manual)_

### Documents

- [x] **AC-21:** The deployment guide explains, for a beginner and without †: what happens after a push, how to follow it, how to roll
      back, and what to do when it fails. The CI/CD figure, HLD, LLD and the service READMEs match what was built.
      _(manual: reviewed by the user)_

## Non-Functional Requirements

- **Cost:** all real runs of this feature together stay under $5. Stored images cost under $0.50 a month. The demo costs at most $0.35 per
  hour with all parts running.
- **Security:** GitHub actions from others are fixed to a commit, as today. A workflow that runs for pull requests never gets
  cloud rights. Everything in the repository and in the workflow logs is public.
- **Speed:** `python scripts/check.py` stays under 10 seconds. The checks of an unaffected service still pass in about 10 seconds.
- **Unchanged:** the local platform works as before, without a Google account. No API or event contract changes.

## Out of Scope

- Test users in the cloud, a claim from submit to outcome, real Gemini calls and the cost of a full demo (032).
- Creating or deleting the infrastructure from GitHub (Q3).
- Own domain name; several environments such as test and production; moving users over in small steps.
- Dashboard and alerts (043). Load tests (041). Keeping the platform running between demos (backlog).
- Integration and end-to-end tests on GitHub (045 decides).

## Open Questions

None. Answered by the user on 2026-12-22, all as proposed:

- **Q1** While the platform is down, a push builds and stores the image, deploys nothing and ends green. The next `up` uses the
  newest image.
- **Q2** While the platform is up, a deployment starts by itself. An approval can be added later without a redesign.
- **Q3** GitHub never runs `up` or `down`. The user runs them on their own computer.
- **Q4** The AI reader in the cloud is set to Gemini, but is not called before 032.
- **Q5** 5 images are kept for each service.
- **Q6** One real run of about 2 to 4 hours on one day, with a go-ahead for each `up`, and `down` the same day.

## Changelog

- 2026-12-22 — Created.
- 2026-12-22 — Approved with the answers to Q1 to Q6, all as proposed.
- 2026-12-23 — AC-18: the identity that may call ai-pre-adjudication is data-uploader's since 024.
- 2026-12-23 — Implemented, closed at the user's request. AC-21 is written but stays open until the user has reviewed the deployment guide.
- 2026-12-23 — AC-21 ticked: the user reviewed section 5.5 of the deployment guide and found it clear.
