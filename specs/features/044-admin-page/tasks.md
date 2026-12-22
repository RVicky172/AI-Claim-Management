# 044 — Admin Page · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred. No task creates anything on Google Cloud.

## Setup

- [x] **T001** — After approval: status of the plan, D-053 (P1 to P3) in `specs/memory/decisions.md`
      **Result (2026-12-22):** Plan approved with P1 to P3 as proposed; D-053 written.
- [x] **T002** — Spike, thrown away: does the sign-in stand-in keep users, roles and passwords when Docker stops and starts it? · result: the volume of plan §10, or
      its fallback · AC-27
      **Result (2026-12-22):** Users, roles and passwords survive stop and start with export and import; no fallback needed. The tokens contain `auth_time`, which T043 needs.

## Contracts

- [x] **T010** — The two events with examples, `/v1/admin` and the optional `actor_name` in the claims API, contracts `README.md`, topics in `create-topics.sh` and
      Terraform · files: `shared/contracts/`, `infra/local/create-topics.sh`, `infra/terraform/demo/kafka.tf` · test: `tests/repo/` · AC-26
      **Result (2026-12-22):** Two events with examples, six paths, two optional name fields, seven topics. Each contract test passes.

## eventkit (`shared/eventkit`)

- [x] **T020** — Tests: which changes are reported and which are not, the picture without content, the group that is never reported, commands report too, requested actions
      and their repeats · files: `tests/test_failures.py`, `tests/test_failure_actions.py` · AC-16, AC-19, AC-20, AC-22, AC-24
      **Result (2026-12-22):** All pass with T021. `tests/recording.py` stands in for the database.
- [x] **T021** — `failures.py`, `failure_actions.py` · test: T020
      **Result (2026-12-22):** Every change of a dead event is reported in its own transaction. Failures of `failed-event-list` are never reported, which prevents a loop.

## Adjudicator and data-uploader

- [x] **T030** — adjudicator reads requests in the group `adjudicator-actions` · files: `service.py`, `tests/test_service.py` · AC-19, AC-23
      **Result (2026-12-22):** Fourth consumer, group `adjudicator-actions`; no new table or connection.
- [x] **T031** `[P]` — data-uploader the same, group `data-uploader-actions` · AC-19, AC-23
      **Result (2026-12-22):** The same, group `data-uploader-actions`.

## Claims system (`services/claims-api`)

- [x] **T040** — Tables and migration `0004_admin` · files: `database.py`, `migrations/` · test: `tests/test_admin_tables.py`, `alembic check` against PostgreSQL · AC-10, AC-16
      **Result (2026-12-22):** Four tables: `access_changes`, `access_ended`, `failure_reports`, `failure_history`. Up, down, up again and `alembic check` against PostgreSQL without a difference. No test file of its own: the tables are covered by `test_users.py` and `test_failures.py`.
- [x] **T041** — Failed events: tests, then `failures.py` (copy, list, one, request) and the consumers in `worker.py` · AC-16, AC-17, AC-18, AC-19, AC-20, AC-21, AC-22, AC-23
      **Result (2026-12-22):** A repository test names every consumer group that the page does not know.
- [x] **T042** — Users: tests, then `firebase.py` and `users.py` (list, create, change, record) · AC-3, AC-4, AC-6, AC-7, AC-8, AC-10, AC-11, AC-12, AC-15, AC-30, AC-31, AC-32, AC-33
      **Result (2026-12-22):** Record first, then Firebase, then complete; one change at a time by a lock in PostgreSQL.
- [x] **T043** — Removed access: tests, then the check in `auth.py` · AC-13, AC-14
      **Result (2026-12-22):** One lookup by primary key per staff request, 0.035 ms in PostgreSQL. Works from the next request on, not only within 60 seconds.
- [x] **T044** — Routes and permissions · files: `routes.py`, `tests/test_auth.py`, `tests/test_openapi.py` · AC-1, AC-12
      **Result (2026-12-22):** Four permissions, `user:read`, `user:manage`, `failure:read`, `failure:replay`, for admins only.
- [x] **T045** — Names of staff in reviews · files: `reviews.py`, `tests/test_reviews.py` · AC-25
      **Result (2026-12-22):** If Firebase does not answer, the page shows the user ID.

## Website (`services/web`)

- [x] **T050** — Users: list, one user with form, confirmation and changes, new user · files: `src/features/admin/` · AC-2, AC-5, AC-6, AC-9, AC-12, AC-15, AC-30, AC-31, AC-33
      **Result (2026-12-22):** List, one user with confirmation and changes, new user with the first password shown once.
- [x] **T051** — Failed events: list with filters, one event, replay and discard · AC-2, AC-17, AC-18, AC-19, AC-20, AC-21, AC-23
      **Result (2026-12-22):** List with three filters, one event with history, replay and discard. The page asks again every 2 seconds while a request is open.
- [x] **T052** — Names in the review page; an ended session leads to the sign-in page · AC-13, AC-25
      **Result (2026-12-22):** A refused session leads to the sign-in page.

## Local platform and Terraform

- [x] **T060** — Local start keeps users and roles · files: `compose.yaml`, `infra/local/` · test: `tests/repo/test_local_users.py` · AC-27
      **Result (2026-12-22):** Volume `auth`; `setup.py` adds missing users and leaves roles alone. `docker compose down` and `up`: changed role kept, 0 users added.
- [x] **T061** `[P]` — Role `claimsUserAdmin` · files: `infra/terraform/base/` · test: its Terraform tests · AC-28
      **Result (2026-12-22):** `base/users.tf`, three rights, none to delete. Not applied; 034 tries whether they are enough.

## Trying it in Docker

- [x] **T070** — Users: create one of each role and sign in; change access; an old session is refused; stop and start · AC-13, AC-27, AC-30
      **Result (2026-12-22):** One user of each role created and signed in; same address twice 409; outdated values 409; own access 403; removed role refused at the next request. Two admins against each other, 5 times: exactly one succeeded each time. Difference to Google: the sign-in stand-in renews tokens of ended sessions.
- [x] **T071** — Failed events: one dies in each service, replay after repair, failure after replay, request while the service is stopped, discard, commands · AC-16, AC-19,
      AC-20, AC-23
      **Result (2026-12-22):** Broken events listed after 0.2 to 0.7 s. Replay that fails again: open again after 2.5 and 5.1 s. Replay after repair: solved after 4.2 s. adjudicator stopped: the request waited and was carried out 1.6 s after its start. `list` and `discard` as commands, shown on the page after 0.5 s.
- [x] **T072** — All eight samples still end as expected; both pages looked at in a browser if one is available
      **Result (2026-12-22):** All eight as expected, 3.1 s in all. In headless Edge: new user by keyboard only, change, ended session, failed events; nothing too wide at 375 px. Two small layout faults found and fixed. Lists measured locally, 60 calls each: users p95 33 ms, failed events 31 ms, staff list 33 ms. 610 log lines without an email address or a note.

## Documents and verify

- [x] **T080** — Documents of AC-29 · files: `docs/`, `services/*/README.md`
      **Result (2026-12-22):** Users and access, failure handling, requirements, glossary, four system pages, HLD, LLD, Kafka, Terraform, deployment and local guides, six READMEs. Five diagrams changed, one new (26, tables for the admin pages).
- [x] **T081** — *My claims* for claimants only · files: contract, `auth.py`, `database.py`, `App.tsx`, `router.tsx` · AC-34
      **Result (2026-12-22):** Asked for by the user after the first look. Own permission `document:open`, because staff still open documents they review.
- [x] **T090** — `specs/architecture.md`; slow tests listed under 045 in `specs/roadmap.md`
      **Result (2026-12-22):** Done, with two learnings.
- [x] **T091** — All gates green, images build; record the numbers
      **Result (2026-12-22):** `python scripts/check.py`: all eight projects pass in 7.3 s. Terraform tests of `demo`: 23 passed; `base` runs in the gate. All images build. Not run: `--integration` and `--e2e` (045).
- [x] **T092** — Tick the ACs, status `Implemented`, roadmap, progress, memory
      **Result (2026-12-22):** All 34 criteria ticked; Phase 2.5 is complete.

## AC coverage

| AC | Tasks | AC | Tasks |
| --- | --- | --- | --- |
| AC-1 | T044 | AC-18 | T041, T051 |
| AC-2 | T050, T051 | AC-19 | T020, T030, T031, T041, T071 |
| AC-3, AC-4 | T042 | AC-20 | T020, T041, T051, T071 |
| AC-5 | T050 | AC-21 | T041, T051 |
| AC-6 | T042, T050 | AC-22 | T020, T041 |
| AC-7, AC-8 | T042 | AC-23 | T030, T031, T041, T071 |
| AC-9 | T050 | AC-24 | T020, T071 |
| AC-10, AC-11 | T042 | AC-25 | T045, T052 |
| AC-12 | T042, T044, T050 | AC-26 | T010 |
| AC-13 | T043, T052, T070 | AC-27 | T002, T060, T070 |
| AC-14 | T043 | AC-28 | T061 |
| AC-15 | T042, T050 | AC-29 | T080 |
| AC-16 | T020, T041, T071 | AC-30, AC-31 | T042, T050, T070 |
| AC-17 | T041, T051 | AC-32, AC-33 | T042, T050 |
| AC-34 | T081 | | |
