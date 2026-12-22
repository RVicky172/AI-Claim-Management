# 030 — Cloud Foundation · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved (second version: Terraform in place of scripts) <!-- Draft | Approved -->

## Approach

**§1 Infrastructure as code.** Terraform files describe the resources; Terraform finds out what is missing, in which order to
create it, and what to delete. The first version of this plan used `gcloud` scripts, because learning `gcloud` was a goal.
Up and down of everything is exactly what `apply` and `destroy` do, and scripts would have to repeat much of it: compare,
order, retry, continue after a failure (D-042). `gcloud` is still used for looking around (setup guide 1.9).

**§2 Two folders, two lifetimes.** `base` is applied once and stays: APIs, identities, project roles, image store,
sign-in. None of it runs. `demo` is created and destroyed each time: Kafka, databases, secrets, bucket, and from 031 the
services. Two folders with separate state make it impossible for down to touch the base. Identities are found by their
fixed names, so `demo` does not read the state of `base`.

**§3 State.** Terraform's list of what it created is in a private bucket with old versions, not on one computer. If it were
lost while Kafka runs, `destroy` would do nothing and Kafka would keep costing money. The bucket is made by one `gcloud` command,
since Terraform needs it before it starts. Its name contains the project ID, so it is given from an ignored file.

**§4 Everything can be deleted.** Protection from deletion is off, backups are off, the bucket is deleted with its files, soft
delete is off. In a real system these would be on; here the spec asks for the opposite, and a comment in the code says so.

**§5 One instance per database.** Terraform's database users join a powerful role on their instance, so two users on one
instance would not be separated without extra SQL. Two instances need none, share no capacity and do not fail together.
D-007 chose one to save money every month; now they exist only during a demo, at about one cent per hour more.

**§6 Passwords.** Terraform normally writes every value into its state. Write-only arguments (Terraform 1.11 and later) avoid
this. The random password goes into Secret Manager first; the database user then takes it from there, so both always
agree, also when an `apply` stops between the two and is repeated.

**§7 Status asks Google Cloud, not Terraform.** `infra/status.py`, standard library only, lists what runs in the project
through `gcloud`. It is an independent check: it also finds parts that Terraform does not know.

**§8 The gate.** `scripts/check.py` gets one more project, `terraform`: format, validate, and `terraform test` with a mocked
provider, which needs no account. It gets its own GitHub workflow. The first task measures whether this fits into 10
seconds; if `terraform test` does not, it runs only on GitHub and on demand, and the fast gate keeps the rest.

**§9 Documentation.** HLD 3.10 (services and why, figure 23), HLD 3.11 (what exists when, figure 24), LLD 4.18
(resources) and guide 5.3 and 5.6 are written with this plan, marked as target. The feature corrects them to
what was built and measured, and removes the † marks.

**§10 Real run last.** Base twice; up without Kafka, so that mistakes are found while the cost is cents; up with Kafka;
status; down; status. Each step has its own go-ahead.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `infra/terraform/base/*.tf` | new | What stays |
| `infra/terraform/demo/*.tf` | new | What goes up and down: `database.tf`, `bucket.tf`, `kafka.tf` |
| `infra/terraform/*/tests/*.tftest.hcl` | new | Fast tests with a mocked provider |
| `infra/terraform/*/.terraform.lock.hcl` | new | Fixed provider version with checksums |
| `infra/terraform/README.md` | new | How to use it, what it costs, what to do after an error |
| `infra/status.py`, `tests/repo/test_status.py` | new | §7 |
| `tests/repo/test_terraform.py` | new | LLD list complete; nothing private in the repository |
| `scripts/check.py`, `tests/repo/test_check.py`, `test_workflows.py` | modify | §8 |
| `.github/workflows/terraform.yml`, `check.yml` | new, modify | §8 |
| `.gitignore` | modify | State, plans, local values |
| `docs/`, `specs/architecture.md`, `specs/memory/` | modify | §9; evidence for NFR-7 and NFR-9 |

## Data Structures & Interfaces

```
terraform -chdir=infra/terraform/base apply       once
terraform -chdir=infra/terraform/demo apply       up
terraform -chdir=infra/terraform/demo destroy     down
python infra/status.py                            what runs; exit 0 nothing, 3 something runs, 1 could not read
```

```hcl
variable "project_id" { type = string }                      # no default (AC-2)
variable "kafka"      { type = bool, default = true }        # false for the first real run (§10)

base outputs   firebase_api_key, firebase_project_id         # public values for the web service
demo outputs   kafka_bootstrap, cost_per_hour, down          # `down`: the command, and what it deletes
```

## Techniques

- **Versions:** Terraform 1.11 or later (1.17.0 is installed here); provider `hashicorp/google` 8. The lock file holds checksums
  for Windows and Linux.
- **Rights are added, not replaced** (`_iam_member`, never `_iam_policy`), so Terraform cannot remove the owner's access.
- **Signing URLs** needs Token Creator of `sa-claims-api` on itself only, not on the project.
- **Web address before the web service:** `https://web-PROJECT_NUMBER.us-central1.run.app` is documented as predictable.
- **License:** Terraform is free to use here under the Business Source License. OpenTofu reads the same files if that ever matters.

Checked in the provider's and HashiCorp's documentation on 2026-12-22: all resource types of LLD 4.18, write-only
password and secret arguments, sign-in without own registration, mocked tests without an account, locking of the
state in a bucket. Kafka may take up to 60 minutes to create and 30 to delete before Terraform gives up.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-4, AC-5, AC-14, AC-15, AC-16 | Real run, T042 to T045. This is Terraform's own behaviour; we do not test Terraform | manual |
| AC-2, AC-7, AC-18 | `base.tftest.hcl` | unit, manual |
| AC-3, AC-6, AC-20 | `test_terraform.py`; the state searched in the real run | unit, manual |
| AC-8, AC-9 | `data.tftest.hcl` | unit, manual |
| AC-10 | `bucket.tftest.hcl` | unit, manual |
| AC-11, AC-13 | `kafka.tftest.hcl`: topics, texts | unit, manual |
| AC-12 | `data.tftest.hcl`, `bucket.tftest.hcl`: nothing protected, nothing kept | unit, manual |
| AC-17 | `test_status.py` | unit, manual |
| AC-19 | Documents and figures reviewed by the user | manual |

## Risks & Mitigations

- **The trial may not allow Kafka.** Check the limit (guide 1.8) before the first up. If it is refused: stop and plan the
  fallback of guide 5.7.
- **The gate gets slower.** Measured first (T001), with the way out in §8.
- **Down is interrupted.** The state stays locked and parts stay up. The README explains the unlock; repeating down continues;
  `status` shows what is left.
- **Sign-in settings cannot be deleted**, only changed. They are in `base`, cost nothing by themselves, and go with the
  project. The free limits were not confirmed; read the price page before the first run.
- **Data loss by design.** Down deletes all claims. Terraform lists everything first, and the data is fictional.
- **Trial clock.** The 90 days start at sign-up. The account is made only when all fast tests pass.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-22, then adjusted for Terraform, see its Changelog |
| II. Test-gated delivery | ✅ | Mocked tests; the real run is recorded |
| III. Small dependencies | ✅ | One new tool, asked for by the user (D-042, `tech-stack.md`); no new Python package |
| IV. Memory maintained | ✅ | D-041, D-042 |
| V. Services independent | ✅ | One identity and one database instance per service |
| VI. Events never lost | ✅ | Holds while the platform is up. Down deletes the whole system with its claims, on purpose (D-041) |
| VII. AI reports, rules decide | – | Not touched |
| VIII. Local first, cost aware | ✅ | `destroy` removes everything billed by the hour; `status` checks it |
| IX. Secure and fictional | ✅ | No keys; passwords not in state; project ID not in the public repository |
| X. Asynchronous Python | – | No service code |

## Decided by the User (2026-12-22)

- **P1** Terraform in place of scripts (§1).
- **P2** One database instance each, in place of one for both, for about one cent per hour (§5).
- **P3** The first real up runs without Kafka.
