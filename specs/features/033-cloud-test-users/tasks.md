# 033 — Cloud Test Users · Tasks

> **2026-12-23:** closed.

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. **(ask)** = changes something on Google Cloud: needs the user's go-ahead first.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred.

## Decisions of the script

- [x] **T010** — Failing tests for `decide` and the passwords: nobody exists; all as wanted, so no steps; one missing; changed role or groups;
      disabled account; file lost; unconfirmed password; `renew`; `remove`; address under another ID; other users untouched ·
      files: `tests/repo/test_cloud_users.py` · AC-1, AC-2, AC-5, AC-6, AC-7, AC-8, AC-9
- [x] **T011** — Users from `DEFAULT_USERS`, fixed IDs, `new_password`, `decide` · files: `infra/cloud_users.py` · test: T010
      **Result (2026-12-22):** T010 and T020 to T022 were written together, before any code: all 50 tests failed. Then all 50 passed, in under 1 s.

## Password file and Google

- [x] **T020** — Failing tests with a stand-in for Google: file written before the first change; stop after every single call, run again, and every
      password in the file is the one the stand-in has; file of another project; an error hidden in a 200 answer of the deletion; file stays
      if a deletion failed · files: `tests/repo/test_cloud_users.py` · AC-1, AC-6, AC-7, AC-8, AC-9
- [x] **T021** — Password file in one move, the five calls, carrying out the steps · files: `infra/cloud_users.py` · test: T020
      **Result (2026-12-22):** The stop is tried before and after every change, 10 for `create` and 5 for `renew`; `create` repaired each one. Beyond the plan: a
      damaged file stops the script and is not overwritten.
- [x] **T022** — Failing tests for the command: project and steps are shown; only `yes` changes something; no sign-in, no project, 403: exit code 1 and
      one sentence; no password or token in any output or command; Git ignores the file · files: `tests/repo/test_cloud_users.py` ·
      AC-3, AC-10, AC-11
- [x] **T023** — `create`, `renew`, `remove`, question, messages · files: `infra/cloud_users.py`, `infra/README.md` · test: T022
      **Result (2026-12-22):** Eleven mistakes made on purpose, all noticed. Real project, answered with `no`: it read the accounts, listed five to create
      and changed nothing, in 2.5 s. Gate: 6.1 s.

## Real runs

- [x] **T030** **(ask)** — Platform down, nothing billed: `create`, `create` again without steps, change one role by hand and set it back, `renew`,
      `remove`, `create`. Read the accounts back; no service account key exists; time each command (limit 60 s). Shows whether an operator
      may create users while public sign-up is off · AC-1, AC-3, AC-5, AC-7, AC-8, AC-12
      **Result (2026-12-22):** All as planned; an operator may create users while public sign-up is off. `create` 9.3 s, repeated 2.4 s, `renew` 5.4 s,
      `remove` 4.2 s. Accounts, roles and groups were read back from Google. All five can sign in through Google's service, with their role
      in the token. A role changed by hand was set back. After `renew`, all old passwords and all old sessions were refused. No password was shown; no
      service account key exists. The five users are there now, and their passwords are in `.local/cloud-users.json`. The website itself follows in T031.
- [x] **T031** **(ask)** — Up without Kafka, about $0.02 per hour: all five sign in on the website, staff pages visible to three of them; `renew`, then
      an old password and an old session are refused; down; `status` shows nothing · AC-4, AC-7
      **Result (2026-12-22):** Tried with a real browser on the public website. All five signed in, each in under 3 s; the link to the staff pages
      showed only for both adjudicators and the admin, and the API refused both claimants (403). After `renew`, all five old passwords and old
      sessions were refused, and the new passwords worked. Down; `status`: nothing is running. Surprise: in the first run, about a minute
      after up, Google itself refused 2 of 10 requests, before our service; soon after, 150 of 150 worked (`learnings.md`). Nothing was changed for it.
- [x] **T032** **(ask)** — At the next `up`, which can be the one of 032: the same passwords still work · AC-13
      **Result (2026-12-23):** all five passwords of 2026-12-22 worked after the next `up` (032 T011).

## Verify

- [x] **T090** — Users document 7.5, new section in the deployment guide for beginners, `specs/architecture.md`; decision in
      `specs/memory/decisions.md`; the user reviews the documents · AC-14
      **Result (2026-12-22):** Users document 7.5 compares local and cloud users; deployment guide 5.10 is new, at the end so that no section
      number changes; `specs/architecture.md` updated. D-046 existed already. The user approved the documents.
- [x] **T091** — Every Definition-of-Done gate green (`specs/constitution.md`), `docker compose build` included; record the numbers.
      **Result (2026-12-22):** `check.py` 7.4 s with the images built at the same time, 6.1 s alone; all seven projects pass. `docker compose build`
      succeeds, 7 s with stored layers. AC-13 is still open until T032.
- [x] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`,
      `specs/memory/MEMORY.md`.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T010, T011, T020, T021, T030 |
| AC-2 | T010, T011 |
| AC-3 | T022, T023, T030 |
| AC-4 | T031 |
| AC-5 | T010, T011, T030 |
| AC-6 | T010, T011, T020, T021 |
| AC-7 | T010, T011, T020, T021, T030, T031 |
| AC-8 | T010, T011, T020, T021, T030 |
| AC-9 | T010, T011, T020, T021 |
| AC-10 | T022, T023 |
| AC-11 | T022, T023 |
| AC-12 | T030 |
| AC-13 | T032 |
| AC-14 | T090 |
