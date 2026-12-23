# 035 — Demo Day · Tasks

**Plan:** `./plan.md` (approved on 2026-12-23)
**(ask)** = needs the user's go-ahead at that moment, even if the plan is approved. When a task is done, tick it and add a **Result (YYYY-MM-DD):** note.

## On the running platform

- [x] **T010** — Click through guide 8.5 on the public website: samples 01 to 07, all three roles, a new user. The user signs in · AC-2
      **Result (2026-12-23):** the user clicked through the website with the test reader and reported that everything worked; nothing to repair.
      The request logs show two claims submitted in that time, and no user was created on the admin page. The user decided to skip the
      remaining samples of 01 to 07 and creating a user in the browser. AC-2 is therefore not proven yet; the demo itself (T021) shows those rows.
- [x] **T011** — Repair what T010 found; correct the guide · files: `docs/gcp/08-demo-guide.md` · test: `python scripts/check.py`
      **Result (2026-12-23):** T010 found nothing to repair. The guide was compared with the code, the samples and the running platform. Corrected: which files to
      add, *In review* on the website, the fields of a decision, one tab for each role (admin was missing), the query for the view `results`, where the logs are,
      the start log, new samples need a new image, changing the reader while the platform is up. Two lines of the deployment guide as well.
- [ ] **T012** — Only if Google accepts the billing account: change to Gemini **(ask)**, run samples 01 to 07 again; otherwise the test reader stays · spec Q1, 032 T013

## The demo

- [ ] **T020** — An hour before: guide 8.4; from now on no push and no Terraform · AC-2
- [ ] **T021** — The demo by guide 8.5; the audience is told which reader runs · AC-4
      **Note (2026-12-23):** the demo took place. Which rows were shown and what the audience was told is not recorded, so AC-2 and AC-4 stay open.

## Down, and up from nothing

- [x] **T030** — Show the list of `terraform plan -destroy` and the cost; count users and BigQuery rows. Changes nothing · AC-3
      **Result (2026-12-23):** 43 to destroy, nothing else. Before: 2 claims with 4 files, 5 users, 2 results in BigQuery.
- [x] **T031** — Down **(ask)**; time; `status`; count again · AC-3
      **Result (2026-12-23):** after the user's yes, 08:52 to 09:03 UTC, 11 min 43 s, 43 destroyed, no errors. `status`: *Nothing is running.* Still there: 5 users, 2 results. `status` was
      run over IPv4 only, see learnings; Google's APIs, asked directly, say the same.
- [ ] **T032** — The next up, by guide 8.3 and 8.4 only; time **(ask)** · AC-1

## Verify

- [ ] **T090** — Guide corrected with the measured times; `docs/README.md` "Keeping the documents current" checked
- [ ] **T091** — Every gate of the Definition of Done green; record the numbers
- [ ] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`, `specs/memory/MEMORY.md`

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T032 |
| AC-2 | T010, T011, T020 |
| AC-3 | T030, T031 |
| AC-4 | T021 |
