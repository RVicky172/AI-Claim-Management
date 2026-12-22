# 044 — Admin Page

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 2.5 · **Created:** 2026-12-22 · **Owner:** Claims, Web, with small parts in Adjudication and AI

## Summary

An admin can already read every claim, but the two things only an admin should do still need a developer: giving people their role, and
repairing events that failed. Today roles come from a file or a script and nobody records who changed them. Failed events can only be
listed and replayed with a command inside the right container. This feature adds an admin area to the website with two pages. **Users** shows
everybody who can sign in and lets an admin create users and change a person's role and claim groups; every change is recorded, and access that was taken
away stops within one minute. **Failed events** shows the events that the services gave up on, in one list, and lets an admin replay or
discard them with a note. With this feature Phase 2.5 is complete.

The numbers Q1 to Q7 point to the user's answers at the end.

## User Stories

- **US-1:** As an admin, I want to see all users with their role and groups, so that I know who may do what.
- **US-2:** As an admin, I want to change a person's role and groups, so that a new adjudicator can start without a developer.
- **US-3:** As an admin, I want access I take away to stop at once, so that somebody who left the team cannot decide claims.
- **US-4:** As an admin, I want to see who changed whose role and when, so that a wrong or dishonest change can be found.
- **US-5:** As an admin, I want one list of the events that failed in any service, so that I notice claims that are stuck.
- **US-6:** As an admin, I want to replay an event after its cause is fixed, or discard one that is no longer needed, so that a stuck claim
  continues without a developer.
- **US-7:** As the owner of the platform, I want no admin to be able to change their own access, so that nobody can give themselves the right to
  approve money.
- **US-8:** As an admin, I want to create a user with any role, so that a new person can start without a script.

## Acceptance Criteria

_(unit)_ = small test, part of the 10-second gate. _(docker)_ = tried once by hand on the running local platform, with the result written in
`tasks.md`. Their automatic versions, and everything that needs a real browser, are listed under 045.

### Who may use it

- [x] **AC-1:** Every admin endpoint is open to admins only. A claimant or an adjudicator gets 403, a caller without a valid token 401. Each has a
      test for "allowed" and for "refused" (AN-2). _(unit)_
- [x] **AC-2:** The website shows the links *Users* and *Failed events* to admins only. Somebody else who opens the address sees "You do not have
      access to this" and no data. _(unit)_

### Users

- [x] **AC-3:** The list shows email, role, groups and last sign-in of each user, 50 per page, and reaches every user. A user without a role, or
      with an unknown one, is shown as claimant, which is how the platform treats them. _(unit)_
- [x] **AC-4:** An admin can give another user the role claimant, adjudicator or admin (Q3). An adjudicator can have any of the groups `MEDICAL`,
      `DENTAL` and `OPTICAL`. Groups for another role, and unknown roles or groups, are refused with 422 and change nothing. _(unit)_
- [x] **AC-5:** An adjudicator without a group is allowed, and the page warns before saving that this person will see no claims. _(unit)_
- [x] **AC-6:** An admin cannot change their own role or groups: the API answers 403 and the page offers no form for the own row (AR-4). _(unit)_
- [x] **AC-7:** At least one admin always remains, also if two admins take the role from each other at the same moment. _(unit)_
- [x] **AC-8:** If two admins change the same user, the second one, who still saw the old values, gets 409 and the page shows the new
      values. Nothing is overwritten unseen. _(unit)_
- [x] **AC-9:** Before saving, the page shows the old and the new access side by side and asks for confirmation. _(unit)_

### Creating users (Q2)

- [x] **AC-30:** An admin can create a user with an email address and the role claimant, adjudicator (with groups) or admin. The same rules as in AC-4 and AC-5
      apply. The person can sign in at once and has that access. _(unit, docker)_
- [x] **AC-31:** The new user gets a random first password of at least 20 characters. It is shown to the admin once, and is never stored by the platform or written
      to a log. _(unit)_
- [x] **AC-32:** An invalid address gets 422, one that is already used 409. Upper and lower case count as the same address. Nothing is created or changed. _(unit)_
- [x] **AC-33:** Creating a user is recorded like a change (AC-10, AC-11), with empty old values. If the account was created but the role could not be set, the person
      is a claimant and the page says so. _(unit)_

### The record of changes (AR-6)

- [x] **AC-10:** Every change stores who changed it, whose access, old role and groups, new role and groups, and when. Saving the same values again
      stores nothing. _(unit)_
- [x] **AC-11:** No change can take effect without its record. If the change itself fails after the record was written, the record says so. _(unit)_
- [x] **AC-12:** The page of a user shows their changes, newest first. No endpoint can change or delete a record. _(unit)_

### Access that was taken away (AN-4)

- [x] **AC-13:** If a person loses a staff role or a group, every staff and admin endpoint refuses their old token within 60 seconds. They
      have to sign in again, and then have the new access. _(unit, docker)_
- [x] **AC-14:** If the platform cannot find out whether access was taken away, staff and admin endpoints answer 503. They never let the person
      in on a guess. The pages of claimants keep working. _(unit)_
- [x] **AC-15:** Access that was only added, such as one more group, does not sign the person out. It arrives within one hour, or at the next sign-in,
      and the page tells the admin so. _(unit)_

### Failed events

- [x] **AC-16:** One list shows the dead events of claims-worker, the adjudicator service and data-uploader (Q1), newest first, 20 per page. Each row
      shows service, event type, claim, kind of error, number of attempts and time of failure. An event appears within 10 seconds after its
      service gave up. _(unit, docker)_
- [x] **AC-17:** The list can be filtered by service, by state (open, replayed, solved, discarded) and by claim ID. It opens with "open". _(unit)_
- [x] **AC-18:** The page of one event also shows the error text (at most 500 characters), a link to the claim, and who did what with it, when and
      why. It does not show the content of the event (Q4). _(unit)_
- [x] **AC-19:** An admin can replay one event. A note of 1 to 500 characters is required. The service that failed tries the event again
      within 10 seconds, with fresh attempts. _(unit, docker)_
- [x] **AC-20:** After a replay the page shows within 10 seconds of the attempt whether it is solved. If it fails for good again, it is open again
      with the new error. _(unit, docker)_
- [x] **AC-21:** An admin can discard an open event, with a note and a confirmation. It is never tried again and stays in the list as discarded (Q5).
      _(unit)_
- [x] **AC-22:** Replaying twice, by a double click or by two admins, has the effect of one replay. An event that is solved or discarded can no
      longer be replayed: 409. _(unit)_
- [x] **AC-23:** If the service that failed is not running, the request waits and is carried out when it is back. Until then the page shows
      "replay requested". _(unit, docker)_
- [x] **AC-24:** The commands `list`, `replay` and `discard` keep working, and what they change is also shown on the page. _(unit)_

### Names of staff

- [x] **AC-25:** Admins see the email of the person who reviewed a claim instead of a user ID. Adjudicators see "you" or "another adjudicator".
      Claimants see no more than today (Q6). _(unit)_

### No claims of their own for staff

- [x] **AC-34:** *My claims* exists for claimants only. Adjudicators and admins do not see the link, start on *Review claims*, and get 403 from the API for the list and
      for a claim read as its owner. They cannot open documents of a claim of their own either. _(unit)_

### Boundaries, setup and documents

- [x] **AC-26:** No service reads another service's database. What the services exchange for this feature is described in `shared/contracts/` first, and
      all existing v1 contracts stay backward compatible. _(unit)_
- [x] **AC-27:** Starting the local platform again keeps roles that were changed on the page (Q7). _(unit, docker)_
- [x] **AC-28:** The rights that claims-api needs on Google Cloud to list users, set roles and end sessions are described in Terraform, no wider than the
      platform's own role can make them, and tested with stand-ins. Nothing is created on Google Cloud. _(unit)_
- [x] **AC-29:** The documents describe the new pages: users and access (7.2, 7.4, 7.5), failure handling (8.4), requirements, the system pages of
      each changed service, and the low-level design for the new rights. _(manual)_

## Non-Functional Requirements

- **Performance:** both lists answer in under 500 ms at p95 (NFR-1). The check for removed access adds under 5 ms at p95 (AN-3), so it may use an
  answer up to 60 seconds old. Measured in 041.
- **Security:** refuse by default (AN-1). claims-api is reachable from the internet and gets the right to change users, so only the admin
  endpoints use that right, and the plan has to say what happens if the service itself is attacked.
- **Privacy:** emails are shown to admins only. Emails, notes, error texts and event contents never appear in logs; user IDs may.
- **Accessibility:** both pages work with the keyboard alone and on a 375 pixel wide screen, like the existing pages.
- **Independence:** if the admin pages or the exchange of failed events break, claims are still submitted, read and decided.

## Out of Scope

- Disabling or deleting users, invitations by email, and changing or resetting a password (Q2).
- Replaying all dead events with one click (Q5). The command still can.
- Changing the content of a failed event before replaying it.
- Events that still wait for an automatic retry: they are listed by the command only.
- Alerts when an event dies (observability, Phase 4).
- Recording role changes made by `infra/cloud_users.py` or directly in the Firebase console. Only the page keeps a record.
- Creating the new rights on Google Cloud (034, with the user's go-ahead).

## Open Questions

None. Answered by the user on 2026-12-22 (D-052):

- **Q1** *Failed events* covers claims-worker, the adjudicator service and data-uploader. They exchange events with the claims system.
- **Q2** An admin can create users with every role (AC-30 to AC-33). Changed from the proposal. Disabling and deleting stay out of scope.
- **Q3** An admin can make somebody else an admin, with a confirmation and a record.
- **Q4** The page does not show the content of a failed event.
- **Q5** The page can replay one event and discard one event. "Replay all" stays a command, because it can start many paid AI calls at once.
- **Q6** Admins see the email of a reviewer; adjudicators see "you" or "another adjudicator".
- **Q7** A local start keeps roles changed on the page and only adds missing users. `cloud_users.py create` still sets the five test users back, because it is the way
  out if no admin is left.

## Changelog

- 2026-12-22 — Created.
- 2026-12-22 — Approved with the proposals for Q1 and Q3 to Q7. Q2 changed: an admin can also create users of every role; US-8 and AC-30 to AC-33 added.
- 2026-12-22 — Implemented. Removed access is refused at the next request, earlier than AC-13 asks. AC-28 is proven with stand-ins only; 034 applies it.
- 2026-12-22 — AC-34 added: the user decided that only claimants have *My claims* (D-054).
