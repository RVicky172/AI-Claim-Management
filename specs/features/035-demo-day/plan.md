# 035 — Demo Day · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

Nothing new is built. The [demo guide](../../../docs/gcp/08-demo-guide.md) exists; this feature proves it by using it, and repairs what turns out to be wrong.

**§1 The platform stays up.** It has been up since 2026-12-23, and the user wants it to stay (2026-12-23). So the order is: first everything that works on the running platform,
then the demo, then down. Down runs only after the user says so at that moment; the approval of this plan is not that word.

**§2 Click through the website (AC-2, AC-4).** The user signs in, because passwords are never typed by an agent on the public website, and follows guide 8.5 row by row. Every
row that differs from the guide is noted, then the guide or the code is repaired. A repair of code is a bug fix with a test of its own.

**§3 The complete run (AC-1, AC-3).** "Up from nothing" can only be shown after a down. The cheapest way is to join it with the pause before the demo: down when the user allows
it, up about an hour before the demo, by the guide only. If the user never wants the platform down before the demo, AC-1 is shown at the first up after it.

**§4 Changes near the demo.** From one hour before until the end of the demo: no push to `main`, no Terraform.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `docs/gcp/08-demo-guide.md` | modify | What the runs show: wrong labels, times, missing steps |
| `specs/features/035-demo-day/tasks.md` | new | Tasks with results |
| `infra/terraform/demo/local.auto.tfvars` | local only | The reader: `fake` now |

## Data Structures & Interfaces

None. The two commands of the guide, `terraform apply` and `terraform destroy` in `infra/terraform/demo`, and `python infra/status.py`.

## Techniques

- `up` runs in a PowerShell window of the user's own, not inside an agent's session: that was killed on 2026-12-23 (learnings).
- Before down, `terraform plan -destroy` shows the list without deleting. BigQuery, users and images are in `base` and must not be on it.
- No new dependency.

## Test Approach

| AC | How | Type |
| --- | --- | --- |
| AC-1 | Clock from `apply` to the last tick in guide 8.4; at most 45 minutes | manual |
| AC-2 | Guide 8.5, every row and all seven samples, in a browser, three roles | manual |
| AC-3 | `status` says `Nothing is running.`; count of rows in the view `results` and of the users, before and after | manual |
| AC-4 | The guide says it in 8.2; the presenter confirms that it was said | manual |
| Links and names in the guide | `python scripts/check.py repository` | unit |

## Risks & Mitigations

- Down deletes claims for good → the user is asked at that moment, with the list and the current cost.
- The platform stays up for long: about $7.70 a day → `status` at the start of every session; the user is reminded of the cost, nothing is stopped.
- Up on the running platform replaces the virtual machine (preview of 2026-12-23: 1 to add, 1 to destroy) → no up while it runs, unless the user agrees.
- Old test claims confuse the audience → present as `claimant2@example.com`, whose list is empty.
- Google refuses some requests in the first minutes after up → up an hour ahead (learnings).
- Real Gemini is refused → test reader (spec Q1). Before changing to Gemini: samples 01 to 07 must give their expected outcomes with it.
- Samples get too old → guide 8.5; valid for about five months from 2026-12-06.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved on 2026-12-23. The guide was written before it, on the user's request |
| II. Test-gated delivery | ✅ | Results noted per task; links tested |
| III. Small dependencies | ✅ | None |
| IV. Memory maintained | ✅ | D-057 |
| V, VI, X | ✅ | No service changes |
| VII. AI reports, rules decide | ✅ | Unchanged; the audience is told which reader runs |
| VIII. Local first, cost aware | ⚠️ | The platform stays up between demos, on the user's decision (D-057) |
| IX. Secure and fictional | ✅ | Password file never on a shared screen; fictional samples |

## Points for the user

- **P1** When is the demo? **Open**; needed for T020 only.
- **P2** May the platform go down once before the demo, so that up from nothing is shown (AC-1)? **Answer (2026-12-23):** no. Nothing goes down until the user
  asks for it; AC-1 is shown at the first up after that.
