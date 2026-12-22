# 033 — Cloud Test Users · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 One script, `infra/cloud_users.py`.** Standard library only, like `status.py` and `deploy.py`. It asks `gcloud` for the project and for a
token of your own sign-in, and calls Google's user service (Identity Toolkit) over HTTPS. The token and the passwords travel only inside
requests, never on a command line. *Not used:* Terraform, because passwords would reach its state and `down` must not touch users;
`firebase-admin`, because it would be a new dependency for five calls.

**§2 Which users.** The list stays in one place, `DEFAULT_USERS` in `infra/local/setup.py`, and the script imports it. So local and cloud users
cannot drift apart.

**§3 Which accounts are ours.** Each user gets a fixed ID such as `test-claimant`. The script changes and removes only accounts with
these five IDs. If somebody else already has one of the five email addresses under another ID, it changes nothing and says so (AC-9).

**§4 Read, decide, ask, do.** The script reads the five accounts and the password file, and a pure function turns both into a list of steps.
It shows the project and the steps and waits for `yes`. If there is nothing to do, it says so and does not ask.

**§5 No password is ever lost.** The password file is written **before** Google is told, in one move, so it is never half written. Each entry
says whether Google has confirmed the password. After a stop, the next run sets every unconfirmed password again. A lost file is the same
case: all five are new and unconfirmed (AC-6, Q4). Then the role: Google needs a second call for it, and until then the user is
a claimant, so a stop never gives too much access.

**§6 Renew and remove.** `renew` marks all five as unconfirmed with new passwords, then does §5. With each password it also sets the moment
from which sign-ins count, so an existing session cannot be renewed. A token already given stays valid for up to an hour. `remove` deletes the
five IDs, asks Google whether they are gone, and only then deletes the file.

**§7 The file knows its project.** It holds the project ID. If `gcloud` points to another project, the script stops: otherwise it would
mix the passwords of two projects.

**§8 Real runs.** Create, repeat, sign in by all five on the website, renew, remove, create again. Signing in needs the website, so `up`
without Kafka is enough, at about $0.02 per hour. AC-13 is ticked at the `up` after that.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `infra/cloud_users.py` | new | §1 to §7 |
| `tests/repo/test_cloud_users.py` | new | Fast tests with a stand-in for `gcloud` and Google |
| `docs/shared/03-users-and-access.md` 7.5 | modify | Local and cloud users as built; five users, not only the first admin |
| `docs/gcp/04-deployment-guide.md` | modify | New section for beginners: create, find the passwords, sign in, renew, remove |
| `infra/README.md`, `specs/architecture.md` | modify | One line each |
| `specs/roadmap.md`, `specs/memory/` | modify | Status, decision, progress |

No service, contract, Terraform file or workflow changes.

## Data Structures & Interfaces

```
python infra/cloud_users.py create     create what is missing, set back changed roles; safe to repeat
python infra/cloud_users.py renew      new passwords for all five
python infra/cloud_users.py remove     delete the five users and the password file
Exit code 0: done, or nothing to do · 1: failed, or not confirmed with yes
```

`.local/cloud-users.json`, ignored by Git:

```json
{"project": "...", "users": [
  {"uid": "test-claimant", "email": "claimant@example.com", "role": "claimant", "password": "...", "confirmed": true}
]}
```

```python
def decide(action: str, wanted: list[User], accounts: list[Account], saved: Saved | None) -> list[Step]: ...  # pure
def new_password() -> str: ...  # secrets.token_urlsafe(18): 24 characters


class Google:
    """The five calls; the tests replace what is below them."""

    def lookup(self, users: list[User]) -> list[Account]: ...  # by ID and by email address
    def create(self, user: User, password: str) -> None: ...
    def set_password(self, uid: str, password: str, valid_since: int) -> None: ...
    def set_role(self, user: User) -> None: ...
    def delete(self, uids: list[str]) -> None: ...
```

## Techniques

- **Calls:** `accounts:lookup`, `accounts`, `accounts:update` and `accounts:batchDelete` below `v1/projects/{project}`. With a personal sign-in
  Google also wants the header `x-goog-user-project`; without it the answer is 403.
- **`batchDelete`** can answer 200 and still list errors, so the result is checked with a second lookup.
- **Messages:** only Google's error code and our own sentence are printed, never a request or an answer.
- **A disabled account** of ours is enabled again by `create`, because nobody could sign in with it.

Checked on 2026-12-22: the calls and fields are in Google's published API description, and one read-only lookup in the real project worked
and found none of the addresses. Google's price page: the first 50,000 users who sign in
during a month by email are free, and users who do not sign in cost nothing.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1 | `test_cloud_users.py`: empty project gives five accounts equal to table 7.5; real run | unit, manual |
| AC-2 | Length, all different, new at each call | unit |
| AC-3 | Output and commands of every action, errors included, contain no password; Git ignores the file; real run | unit, manual |
| AC-4 | Five sign-ins on the website | manual |
| AC-5 | Second run has no steps; missing user, changed role | unit, manual |
| AC-6 | Stop after every single call, then run again: every password in the file is the one the stand-in has; file lost | unit |
| AC-7 | New passwords and time limit are sent; old password refused in the real run | unit, manual |
| AC-8 | Only five IDs deleted; file stays if a deletion failed; real run | unit, manual |
| AC-9 | Another user in the project, and one with our address, stay untouched | unit |
| AC-10 | Everything except `yes` sends no change | unit |
| AC-11 | No sign-in, no project, 403: exit code 1, one sentence, no change | unit |
| AC-12 | Existing test of the rights in LLD 4.10 stays green; no key after the real run | unit, manual |
| AC-13 | Sign in after `down` and the next `up` | manual |
| AC-14 | Reviewed by the user | manual |

## Risks & Mitigations

- **Public sign-up is off.** An operator should still be able to create users, but only the lookup was tried. The first real `create` shows it, before the
  documents are written.
- **The password file is plain text on this computer.** The same as locally; the users are fictional, and `renew` replaces everything.
- **The admin can read all claims in the cloud.** All data is fictional. Passwords have 24 random characters, and `remove` exists.
- **Roles are set by a script and not recorded.** The record of role changes comes with 044.
- **The gate gets slower.** Now 6.7 of 10 seconds. The new tests use no network and no waiting.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Approved 2026-12-22 |
| II. Test-gated delivery | ✅ | Decisions are a pure function, tested first |
| III. Small dependencies | ✅ | None added |
| IV. Memory maintained | ✅ | One decision: a script and fixed IDs, not Terraform |
| V. Services independent | ✅ | No service changes |
| VI. Events never lost | – | Not touched |
| VII. AI reports, rules decide | – | Not touched |
| VIII. Local first, cost aware | ✅ | Local users unchanged; nothing billed by the hour |
| IX. Secure and fictional | ✅ | `example.com` only; no keys; passwords neither in Git nor on the screen |
| X. Asynchronous Python | ⚠️ | A short command, not a service: plain calls one after another, like `deploy.py` |

## Decided by the User (2026-12-22)

- **P1** `infra/cloud_users.py` with `create`, `renew` and `remove`; the file is `.local/cloud-users.json`.
- **P2** If one of the five addresses belongs to an account the script did not make, it stops and says so.
- **P3** The real run gets its own `up` without Kafka.
