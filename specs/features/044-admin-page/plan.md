# 044 — Admin Page · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

```
Users          admin ─► claims-api ─► record in the claims database ─► Firebase Authentication ─► record completed

Failed events  adjudicator, data-uploader, claims-worker (each: failed_events in its own database)
                 │ failed-event.changed.v1, through the outbox             ▲ failed-event.action-requested.v1
                 ▼                                                         │
               claims-worker ─► copy in the claims database ◄─ claims-api ─┘ ◄─ admin
```

**§1 Contracts first.** Two new events and the new paths under `/v1/admin` (below). Existing paths only get optional fields. The dead-letter topic stays as it is:
it carries the content of the event, which the page must not show, and it does not say when an event is solved.

**§2 eventkit reports what happens to dead events.** Whenever an event becomes dead, is replayed, tried again after a replay, solved or discarded, the
same transaction adds a `failed-event.changed.v1` to the outbox. It is a complete picture without the content, so only the newest one counts. "Newest"
is `updated_at`, taken from the clock while the row is locked; no service needs a new column. The commands use the same functions, so the page sees
their changes too (AC-24). A new handler carries out requested actions: replay only if dead, discard only if waiting or dead, otherwise report the
current state again. That makes repeats harmless.

*One loop has to be prevented:* if storing the copy fails, that failure must not be reported, or it would cause the next one. Failures of the
group `failed-event-list` are therefore never reported. They are visible with the command only.

**§3 Each service joins with one consumer.** adjudicator, data-uploader and claims-worker each read the requests in a group of their own (`adjudicator-actions`,
and so on) and skip those for other services. The consumer group in the event tells whose it is. No migrations in adjudicator and data-uploader.

**§4 The copy in the claims database.** claims-worker saves the picture in `failure_reports` and adds a line to `failure_history`, only if it is newer than the
stored one. claims-api reads the list from there. A replay locks the row, checks that it is dead and has no open request, notes the request, and
adds the event to the outbox, all in one transaction. The page shows "replay requested" until a newer picture arrives. The claim ID is the Kafka key of
the failed event; if it is not a valid ID, the page shows no link.

**§5 Changing access: two systems, one record.** The database and Firebase cannot share a transaction, so a change has these steps, while a lock in PostgreSQL
allows only one change at a time:

1. Read the caller and the target from Firebase. The caller must still be admin there, must not be the target, and the old values sent by
   the page must match.
2. Save the record as `STARTED`. If access is taken away, also save "sessions from before now do not count".
3. Set role and groups in Firebase. If access is taken away, end the sessions there.
4. Set the record to `DONE` and move the time of step 2 forward to now. If step 3 failed: `FAILED`.

After a crash between 2 and 4 the record stays `STARTED`. The page shows it as "not confirmed", and saving again repeats the change. Since the caller stays admin and
cannot change themselves, at least one admin always remains, without counting (AC-7).

**§6 Checking for removed access.** For every token with a staff role, `caller()` compares the time of sign-in (`auth_time`) with the time saved in `access_ended`. An older
session gets 401. This is one lookup by primary key in the claims database, so it works from the next request on, and covers all endpoints that staff use, also
opening documents. If the database does not answer: 503. Claimants' requests skip the check.

*Not chosen:* asking Firebase on every request (`check_revoked`). It is a call over the network, which does not fit into 5 ms (AN-3), or needs a cache.

**§7 Creating users.** The server makes the user ID and a random password of 24 characters. Steps as in §5: record, create the account, set the role, complete. The answer
contains the password once, with `Cache-Control: no-store`; it is not stored or logged. If only the role fails, the answer still contains the password and says
that the person is a claimant for now. If the answer itself is lost, the password is lost too: that account stays unused, and the admin can take its role away.

**§8 Names of staff.** History and review get an optional `actor_name`: the email for an admin; "you" or "another adjudicator" for an adjudicator. Emails are looked
up in Firebase in one call. If that fails, the page shows the user ID and still works. Claimant answers do not change.

**§9 Website.** New folder `features/admin` with users, one user, new user, failed events and one failed event. The links depend on the role, as for *Review claims*. While a
request is open, the page of a failed event asks again every 2 seconds. When a session was ended, the website goes to the sign-in page.

**§10 Local start.** The sign-in stand-in keeps users in memory only, so each restart loses them. It gets a volume: export when it stops, import when it starts. `setup.py` then
only adds users that are missing. If somebody deleted `users.json` to get new passwords, it sets the passwords of the five test users and leaves their roles alone.

**§11 Terraform, tested with stand-ins only.** A role of our own, `claimsUserAdmin`, with `firebaseauth.users.get`, `.create` and `.update`, for `sa-claims-api`. No right to delete.
Two more topics. 034 creates them.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/events/failed-event.{changed,action-requested}.v1.schema.json`, examples, `README.md` | new, modify | §1 |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | §1, §8 |
| `shared/eventkit/eventkit/{failures,consumer}.py` | modify | §2: report changes |
| `shared/eventkit/eventkit/failure_actions.py` | new | §2: carry out requests |
| `services/adjudicator/adjudicator/service.py`, `services/data-uploader/data_uploader/service.py` | modify | §3 |
| `services/claims-api/claims_api/worker.py` | modify | §3, §4: two more consumers |
| `services/claims-api/claims_api/failures.py` | new | §4: save the copy, list, request |
| `services/claims-api/claims_api/users.py` | new | §5, §7: list, create, change, record |
| `services/claims-api/claims_api/firebase.py` | new | The only file that changes users in Firebase; replaced in tests |
| `services/claims-api/claims_api/{auth,routes,database,reviews,main}.py`, migration `0004_admin` | modify, new | §4 to §8 |
| `services/web/src/features/admin/`, `App.tsx`, `api.ts`, `session.ts` | new, modify | §9 |
| `compose.yaml`, `infra/local/{auth/Dockerfile,setup.py,create-topics.sh,README.md}` | modify | §10, topics |
| `infra/terraform/base/`, `infra/terraform/demo/kafka.tf`, their tests | modify | §11 |
| `tests/repo/`, `docs/`, `specs/` | modify | Topics, groups, documents (AC-29) |

## Data Structures & Interfaces

| Path under `/v1/admin` | Permission | Answer |
| --- | --- | --- |
| `GET /users?cursor=` | `user:read` | 50 users: ID, email, role, groups, last sign-in |
| `POST /users` `{email, role, claim_types}` | `user:manage` | 201 with the user and `first_password`; 409 `EMAIL_IN_USE` |
| `GET /users/{id}` | `user:read` | User and their changes, newest first |
| `POST /users/{id}/access` `{role, claim_types, expected: {role, claim_types}}` | `user:manage` | User; 403 `OWN_ACCESS`; 409 `ACCESS_CHANGED` |
| `GET /failures?service=&state=&claim_id=&cursor=` | `failure:read` | 20 failures |
| `GET /failures/{id}` | `failure:read` | Failure with error text and history |
| `POST /failures/{id}/actions` `{action: REPLAY or DISCARD, note}` | `failure:replay` | 202; 409 `NOT_OPEN` |

```json
{"event_type": "failed-event.changed.v1", "data": {"failure_id": "...", "consumer_group": "adjudicator", "source_topic": "claim.submitted.v1", "key": "...",
  "status": "DEAD", "error": {"type": "...", "message": "..."}, "attempts": 4, "first_failed_at": "...", "changed_at": "...", "next_attempt_at": null, "handled_by": null, "note": null}}
{"event_type": "failed-event.action-requested.v1", "data": {"failure_id": "...", "consumer_group": "adjudicator", "action": "REPLAY", "by": "admin-user-id", "note": "..."}}
```

Kafka key of both: `failure_id`. New tables in the claims database:

| Table | Columns |
| --- | --- |
| `access_changes` | `id`, `changed_by`, `user_id`, `old_role`, `old_claim_types` (both empty for a new user), `new_role`, `new_claim_types`, `status`, `created_at`, `completed_at` |
| `access_ended` | `user_id` (key), `ended_at` |
| `failure_reports` | The picture above, `claim_id`, `requested_action`; who asked and when is in the history |
| `failure_history` | `failure_id`, `event`, `error_type`, `by`, `note`, `at` |

States on the page: open = `DEAD`; replayed = `WAITING`, or `DEAD` with an open request; solved = `RESOLVED`; discarded = `DISCARDED`.

## Techniques

- **No new dependency.** `firebase-admin` is already used and can list, create and change users. It blocks, so it runs through `asyncio.to_thread`.
- **Times:** the outbox is read every 0.5 s and due retries every 5 s, so a replay normally starts within about 6 of the 10 seconds allowed.
- **Connections:** no pool grows, so the sum in LLD 4.14 stays. A change of access holds one of the four connections of claims-api while it calls Firebase, for at
  most 10 seconds.
- **Rights:** the names of the three Firebase permissions are in Google's lists. That they are enough for these calls is not proven; 034 tries it.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1 | `test_auth.py`: every admin route with each role | unit |
| AC-2 | `admin/access.test.tsx` | unit |
| AC-3 to AC-8, AC-10, AC-11 | `test_users.py`: stand-in for Firebase, recording database; failure after each step | unit |
| AC-9, AC-5 (warning), AC-15 (hint) | `admin/users.test.tsx` | unit |
| AC-12 | `test_users.py`, `test_openapi.py`: no path to change a record | unit, contract |
| AC-13, AC-14 | `test_auth.py`: older and newer session, claimant, database down; tried in Docker | unit, docker |
| AC-15 | `test_users.py`: added access ends no session | unit |
| AC-16, AC-17 | eventkit `test_failures.py`, claims-api `test_failures.py`; tried in Docker | unit, docker |
| AC-18, AC-21 | `test_failures.py`, `admin/failures.test.tsx` | unit |
| AC-19, AC-20, AC-23 | eventkit `test_failure_actions.py`, `test_failures.py`; Docker with a stopped adjudicator | unit, docker |
| AC-22 | `test_failures.py`, `test_failure_actions.py`: the same request twice | unit |
| AC-24 | eventkit `test_failures.py`: commands report too | unit |
| AC-25 | `test_reviews.py`, `reviews/review-page.test.tsx` | unit |
| AC-26 | `tests/repo/test_boundaries.py`, contract tests of each service | unit, contract |
| AC-27 | `tests/repo` for `setup.py`; stop and start in Docker | unit, docker |
| AC-28 | `infra/terraform/*/tests/` | unit |
| AC-29 | Read through | manual |
| AC-30 to AC-33 | `test_users.py`, `admin/users.test.tsx`; sign-in as a new user in Docker | unit, docker |

For 045: the SQL against real PostgreSQL, two admins at the same moment, a crash between the steps of §5, and the pages in a real browser.

## Risks & Mitigations

- **The stand-in may not save its users when Docker stops it.** Spike first: change a role, `docker compose down`, start, look. Fallback: export after each start and every
  30 seconds as well.
- **An attacker who takes over claims-api could change users.** Before, they could not. The right to delete is missing, and only `firebase.py` uses the rest, but Google
  cannot limit a right to our admin endpoints. See P2.
- **An admin can create a second person and use it to decide claims.** Whoever creates users can always do this. The record shows it; nothing prevents it. See P1.
- **The record lives in the claims database, which `down` deletes on Google Cloud**, while the users stay. Accepted for a demo; stated in the documents.
- **Events that died before this feature** are not on the page. The command lists them, and replaying them there also brings them onto the page.
- **eventkit changes for all services at once.** The new report is added beside the existing behaviour, and services are changed one after the other. A service without
  the new consumer still reports failures, but does not carry out requests yet.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-22, with creating users added |
| II. Test-gated delivery | ✅ | Tests first in every group; spike for the one risky unknown |
| III. Small dependencies | ✅ | None new |
| IV. Memory maintained | ✅ | D-052 and D-053 written |
| V. Services independent | ✅ | Contract first; events, no access to other databases; one task group per service |
| VI. Events never lost | ✅ | Outbox both ways; repeats harmless; the loop in §2 prevented |
| VII. AI reports, rules decide | ✅ | Not touched |
| VIII. Local first, cost aware | ✅ | Two more topics, no new container; "replay all" stays off the page |
| IX. Secure and fictional | ⚠️ | claims-api gets the right to create and change users (P2). No emails, notes or passwords in logs |
| X. Asynchronous Python | ✅ | Firebase calls through `asyncio.to_thread` |

## Points Decided

By the user on 2026-12-22, as proposed (D-053):

- **P1** The page shows a random first password once, and the admin passes it on. The admin then knows it, and the person cannot change it on our website yet.
- **P2** claims-api changes users, not a separate admin service.
- **P3** Removed access is looked up in our own database (§6). Changes made outside the page do not end a running session at once, but within an hour.
