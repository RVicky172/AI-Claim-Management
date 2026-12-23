# 032 — Google Cloud Demo · Tasks

**Plan:** `./plan.md`
**(ask)** = changes something on Google Cloud: needs the user's go-ahead. For T001 to T031 the user gave it on 2026-12-23.

## Step 1 — service by service

- [x] **T001** — Plan and apply `base`: identity of data-uploader, its rights, BigQuery, `claimsUserAdmin` **(ask)** · AC-1
      **Result (2026-12-23):** 13 added, 0 changed, 0 destroyed.
- [x] **T002** — Complete `up`, Kafka included **(ask)** · AC-2
      **Result (2026-12-23):** 03:47 to 04:16 UTC. Kafka took 27 minutes. The first run was killed with its session; repaired by importing, nothing deleted (learnings).
- [x] **T010** — web, claims-api, ai-pre-adjudication · AC-3
      **Result (2026-12-23):** web 200, claims-api ready with its database, 401 without sign-in; ai-pre-adjudication refuses an outsider with 403.
- [x] **T011** — Old passwords still work (was 033 T032); an admin creates a user, who signs in · AC-5, AC-6
      **Result (2026-12-23):** All five passwords of 2026-12-22 work, and each role reaches only its own pages. The admin created a claimant, who signed
      in at once with the first password. So the three rights of `claimsUserAdmin` are enough. Tried through the API; the pages follow in T031.
- [x] **T012** — claims-worker, adjudicator, data-uploader and its machine · AC-4
      **Result (2026-12-23):** Both workers `connected`. The machine runs without a public address and reached images, Kafka, Cloud Run, Storage and BigQuery;
      `data-uploader started` 39 s after its start.
- [ ] **T013** — Samples 01 to 08 with real Gemini; rows in BigQuery · AC-7, AC-8
      **So far (2026-12-23):** All eight ran through every service in at most 34 s; one row per claim in BigQuery. 04 to 08 ended as expected, but 01 to 03 went to a person,
      because Gemini read nothing. Two causes. (1) Our form: `maxItems: 200` makes Gemini refuse every request with 400. Repaired as prompt version v2, tested, not deployed
      yet. (2) Google: 403 `Access requires an eligible paid billing account in a supported region`. **Open:** the user decides about the billing account. 05 to 07 also prove
      little until Gemini reads them.
      **Later the same day:** with v2 live, real Gemini read 01 and it was approved in 15 s; most other requests still got the 403. For the demo the user chose the fake
      reader (Terraform variable `ai_provider`). With it all eight samples end as expected, in at most 25 s. AC-7 stays open: it asks for real Gemini. After a change of a
      service with Terraform, move the traffic by hand: a deployment pins it to one version, and Terraform leaves that alone.

## Step 2 — all at once

- [x] **T020** — The choice `all` in `release.yml`, test first · files: `.github/workflows/release.yml`, `tests/repo/test_workflows.py` · AC-9
      **Result (2026-12-23):** the test failed before the change and passes after it.
- [x] **T030** — Run it on GitHub while the platform is up; submit a claim afterwards **(ask)** · AC-10
      **Result (2026-12-23):** Run 51245810322: five checks, then five deployments, all green in 3 min 9 s. Every Cloud Run part runs `dd31a70`. The machine still runs the image
      of `up`, as designed (D-049).
- [ ] **T031** — Moved to 035 AC-2: the website in a real browser, in all three roles · AC-11

## Down

- [ ] **T040** — Moved to 035 AC-3: down; `status`; users and BigQuery still there **(ask)** · AC-12
- [ ] **T041** — A day later: cost in Billing (also of 2026-12-22: was 030 T045 and 031 T067); number of stored images; delete the trial images named in 031 T067 **(ask)** · AC-13
      **So far (2026-12-23):** the clean-up works: 23 images, at most 5 for each service. Of the four trial images it had removed two; the other two (claims-api `b9097cb7db8b`,
      adjudicator `cf5eb1b42ee1`) were deleted after the user's yes, 21 are left. **Open:** the cost, only visible in the billing console; expected about $0.35 for 031 and $1.70 for 2026-12-23.

## Added on the way

- [x] **T080** — One document with every Google Cloud service and one workflow figure each (user, 2026-12-23) · files:
      `docs/gcp/07-services-and-workflows.md`, `scripts/draw_diagrams.py` (figures 27 to 41)

## Verify

- [x] **T090** — Deployment guide, HLD, LLD, service READMEs, `specs/architecture.md` (also what was open in 031 T090) · all
      **Result (2026-12-23):** 25 documents and figures 22 and 24 say what is true since the demo; no *not applied yet*, † or "nothing is deployed" is left. Also corrected: the
      adjudicator's README still gave it the right to call the AI, the agent's README named the wrong caller, and 5.4 showed commands that nobody uses.
- [ ] **T091** — All gates of the Definition of Done
- [ ] **T092** — Tick ACs, close 030, 031 and 033 with this feature, `roadmap.md`, `progress.md`, `MEMORY.md`

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T001 |
| AC-2 | T002 |
| AC-3 | T010 |
| AC-4 | T012 |
| AC-5, AC-6 | T011 |
| AC-7, AC-8 | T013 |
| AC-9 | T020 |
| AC-10 | T030 |
| AC-11 | T031 |
| AC-12 | T040 |
| AC-13 | T041 |
