# 7. Users, roles and groups

How the platform knows who somebody is and what they may do. The three roles are the smallest set that covers the
whole process from start to end.

## 7.1 Roles

| Role | Who | In short |
| --- | --- | --- |
| **Claimant** | Anyone who signs in and is not staff | Submits claims and sees only their own. **Only claimants submit claims.** |
| **Adjudicator** | Staff who check claims | Sees the claims of their groups, checks the AI result, confirms or changes the outcome |
| **Admin** | Runs the platform | Sees all claims and all users, gives out roles and groups. Never decides a claim. |

A person has exactly one role. Whoever signs in without a staff role is a claimant. Adjudicators and admins cannot create or submit
claims (D-050): the people who check claims, or give out rights, should not send any.

**Group** = the claim types an adjudicator works on: `MEDICAL`, `DENTAL`, `OPTICAL`, or several. A group is not another
role. It only narrows which claims an adjudicator sees.

Two things share a name. *Adjudicator* is a person in this document. The *adjudicator service* is the program that
applies the automatic rules.

## 7.2 Who may do what

| Action | Claimant | Adjudicator | Admin |
| --- | --- | --- | --- |
| Create, upload, submit a claim | Own | No | No |
| See a claim, its status and documents | Own | Own, and submitted claims in their groups | All submitted claims |
| See what the AI reported, and reviews | No | In their groups | All |
| Confirm or change an outcome, give AI feedback | No | In their groups, **never their own claim** | No |
| List users, give roles and groups | No | No | Yes, **never to themselves** |
| See and replay failed events | No | No | Yes |

Staff views leave out a person's own claims completely: an adjudicator or admin who opens one there gets 404, as for a
claim that does not exist. Staff can only have claims from the time before they became staff. They can still read those under *My claims*;
a draft among them can no longer be submitted.

Why an admin cannot decide claims: whoever can hand out permissions should not also be able to approve money. This
separation of duties means that a fraudulent payment needs two people.

Not added on purpose: supervisor, auditor and amount limits per person. They are common in real claims systems and fit
this model later as a new role or an extra attribute.

## 7.3 How a request is checked

![Access check for one request](../gcp/diagrams/21-access-check.svg)

Three separate questions, in this order:

1. **Who is it?** claims-api verifies the Firebase token on every request. Invalid: 401.
2. **May this role do this at all?** One table in the code maps each role to permissions such as `review:decide`.
   Endpoints ask for a permission, never for a role name. Everything not listed is refused. Missing: 403.
3. **May they do it to this claim?** Checked in the database query itself: owner, or claim type in the person's groups.
   No match: **404**, so nobody can find out which claims exist.

The web app hides buttons a person cannot use. That is for convenience; only the API check counts.

Roles alone cannot express "only your own" or "only dental". That is why role and data are checked together, which is
also what the OWASP authorization guide recommends.

## 7.4 Where the information lives

| Information | Where | Why |
| --- | --- | --- |
| Email, password, user ID | Firebase Authentication | We never handle passwords |
| Role and groups | Firebase *custom claims* inside the ID token: `{"role": "adjudicator", "claim_types": ["DENTAL"]}` | Arrives signed with every request. No database lookup. Limit 1,000 bytes, far above our need. |
| Who changed whose role, and when | `access_changes` table, claims database | Firebase keeps no history |

Custom claims are Firebase's name for extra facts in a token; they have nothing to do with insurance claims.

- A missing or unknown role means claimant. An adjudicator without groups sees no claims of others.
- A role change reaches a person when their token renews, within an hour. When access is **removed**, the admin
  function also ends their sessions, and staff endpoints check for that on every request.
- Only the server can set roles. A user cannot change their own token without breaking its signature.

## 7.5 Test users

The same five users exist locally and on Google Cloud. Only their passwords differ: random, and written to a file.

| | Local | Google Cloud |
| --- | --- | --- |
| Created | Automatically, at the first start | By one command: `python infra/cloud_users.py create` |
| Passwords | `.local/users.json` | `.local/cloud-users.json` |
| New passwords | Delete the file and start again | `python infra/cloud_users.py renew` |
| Add people | Edit the file and start again | Not possible yet (044) |
| How to | [Local guide](../local/01-development-and-testing.md) | [Deployment guide 5.10](../gcp/04-deployment-guide.md#510-test-users-on-google-cloud) |

**Git ignores both files, so they never reach GitHub.** To share your local users with somebody, send them `users.json`; they put
it in the same place before starting. Do not send `cloud-users.json`: the website on Google Cloud is public.

| User | Role | Groups | Used to test |
| --- | --- | --- | --- |
| `claimant@example.com` | Claimant | – | The normal path |
| `claimant2@example.com` | Claimant | – | That one person cannot see another's claims |
| `adjudicator@example.com` | Adjudicator | All three | Review |
| `adjudicator.dental@example.com` | Adjudicator | Dental | That groups limit what is visible |
| `admin@example.com` | Admin | – | Users, all claims, failed events |

`example.com` is reserved for examples and cannot receive mail. On Google Cloud the users stay when the platform goes down, and
nobody can sign up by themselves. Until the admin page exists (044), only the command above creates users there.

## 7.6 Requirements

| ID | Functional | Feature |
| --- | --- | --- |
| AR-1 | Local users for every role exist after the first start | 001 |
| AR-2 | Every endpoint needs a valid token, except health checks | 010 |
| AR-3 | Permissions follow table 7.2 | 010, 023, 044 |
| AR-4 | An adjudicator cannot review their own claim; an admin cannot change their own role | 023, 044 |
| AR-5 | An admin can list users and change role and groups | 044 |
| AR-6 | Every role change is recorded with who, whom, old, new and when | 044 |

| ID | Non-functional | Proof |
| --- | --- | --- |
| AN-1 | Refuse by default: an endpoint without a declared permission fails the tests | Unit test over all routes |
| AN-2 | Every cell of table 7.2 has a test for "allowed" and for "refused" | Unit tests |
| AN-3 | The access check adds under 5 ms, not counting the first key download | Measured in 041 |
| AN-4 | Removed access stops working within 1 minute on staff endpoints | Test in 044 |
| AN-5 | No password or token in Git or in logs | Gate, log test |

## 7.7 End-to-end path through all roles

1. `claimant@` submits sample 05, a claim of $2,500. The outcome is *needs review*.
2. `claimant2@` opens the same address and gets "not found".
3. `adjudicator.dental@` does not see it, because it is a medical claim.
4. `adjudicator@` sees it with the AI result, corrects one field, and approves it.
5. `claimant@` sees *approved*, but not the AI details.
6. `admin@` sees the claim and who decided it, and cannot change it.

## Sources

[Firebase custom claims](https://firebase.google.com/docs/auth/admin/custom-claims) ·
[OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) ·
[Access restriction in a commercial claims product](https://docs.oracle.com/en/industries/insurance/health-insurance-components/claims-4.24.1/security/user-access/data-access-restriction-cla.html)
(restriction by role and approval limit)
