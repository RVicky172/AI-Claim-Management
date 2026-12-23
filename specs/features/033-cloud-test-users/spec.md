# 033 — Cloud Test Users

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 3 · **Created:** 2026-12-22 · **Owner:** Platform

## Summary

After `up`, the website opens on Google Cloud but nobody can sign in: public sign-up is switched off, and the test users of the
local platform exist only in the local stand-in. With this feature the operator runs one command that creates the same five
fictional test users in the cloud project, with new random passwords kept in one local file that Git ignores. Users belong
to the part of the project that is kept, so they are still there at the next demo. The first cloud demo (032) needs them.

## User Stories

- **US-1:** As the operator, I want to create all test users with one command, so that I can sign in minutes after `up`.
- **US-2:** As a tester, I want a user for every role, with the same names as locally, so that the path through all roles
  (`docs/shared/03-users-and-access.md` 7.7) can be walked in the cloud.
- **US-3:** As the project owner, I want passwords that are random, new and never in Git or in a log, because the website is public.
- **US-4:** As the operator, I want to replace all passwords or remove the users again with one command.

## Acceptance Criteria

"Unit" means a fast test that needs no Google account. "Manual" means a real run on Google Cloud, with its result recorded in
`tasks.md`. The **password file** is a file of its own in `.local/`, separate from the one for the local users.

### Create

- [x] **AC-1:** Given a project with none of the test users, when the command ends, then exactly the five users of
      `docs/shared/03-users-and-access.md` 7.5 exist, each with the email address, role and groups of that table. _(unit; manual)_
- [x] **AC-2:** Each password is random, has at least 16 characters and is different from those of the other four and from the local
      ones. _(unit)_
- [x] **AC-3:** The password file holds email address, password, role and groups of each user. Git ignores it. No password appears
      on the screen or in an error message, or is part of a command line that other programs can read. _(unit; manual)_
- [x] **AC-4:** All five can sign in on the public website with the password from the file. The pages for staff are visible to both
      adjudicators and the admin, and not to the two claimants. _(manual)_

### Repeat, renew, remove

- [x] **AC-5:** Running the command again changes no password and creates no second user. A missing user is created again; a changed
      role or group is set back. _(unit; manual)_
- [x] **AC-6:** If the command stops halfway, or the password file is lost, running it again ends with five users whose passwords are all
      in the file. No user is left with a password that nobody knows. _(unit)_
- [x] **AC-7:** One option gives all five users new passwords; the old ones no longer work, and existing sessions cannot be
      renewed. _(unit; manual)_
- [x] **AC-8:** One option removes the five users and the password file. _(unit; manual)_
- [x] **AC-9:** No other user of the project is ever changed or removed. _(unit)_

### Safety

- [x] **AC-10:** Before the first change the command shows the project and what it will do, and waits for `yes`. Any other answer changes
      nothing. _(unit)_
- [x] **AC-11:** Without a sign-in, a project or the needed right, the command changes nothing, ends with an exit code other than 0 and
      says in one sentence what to do. _(unit)_
- [x] **AC-12:** The command uses the operator's own sign-in. No service account key is created, and no service or GitHub gets a new
      right. _(unit: rights unchanged; manual)_
- [x] **AC-13:** The users survive `down` and the next `up`: the same passwords still work. _(manual)_

### Documents

- [x] **AC-14:** The deployment guide explains for a beginner how to create the users, where the passwords are, how to sign in, and how to
      renew and remove them. Section 7.5 of the users document describes local and cloud users as built. _(manual: reviewed by the user)_

## Non-Functional Requirements

- **Speed:** the command ends within 60 seconds. `python scripts/check.py` stays under 10 seconds.
- **Cost:** no new hourly cost. Five users are expected to stay within the free allowance; checked in the plan.
- **Security:** fictional addresses at `example.com` only. The website is public, so every password counts as a real one.
- **Works while the platform is down:** users can be created before `up`; only signing in needs the website.
- **Unchanged:** the local users and their file; no API or event contract.

## Out of Scope

- An admin page to manage users, and the record of role changes (044).
- Public sign-up, password reset by email, sign-in with a second factor.
- Real people as users, or more than these five.
- Submitting a claim in the cloud and real Gemini calls (032).

## Open Questions

None. Answered by the user on 2026-12-22, all as proposed:

- **Q1** All five users are created, not only the first admin; section 7.5 is corrected.
- **Q2** The same email addresses as locally; only the passwords and the file differ.
- **Q3** The users stay after `down`; removing them is a separate option (AC-8).
- **Q4** If the password file is lost, the command may set new passwords without a special option, after it has said so and the user
  has answered `yes`.

## Changelog

- 2026-12-22 — Created.
- 2026-12-22 — Approved with the answers to Q1 to Q4, all as proposed.
- 2026-12-23 — Implemented.
