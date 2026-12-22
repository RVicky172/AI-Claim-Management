# 031 — Continuous Deployment · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Who owns what.** Terraform (`demo`) creates the services, workers and migration jobs with their size, identity, settings and
network. GitHub only changes **which image runs**. So Terraform ignores later changes of the image and of the split between
versions; `up` never puts an older version back (AC-19), and GitHub needs no right to create or delete anything (Q3).

**§2 Images.** One image per service and commit, `claims/<service>:<commit>`. The script refuses to overwrite one. A second tag, `main`,
points to the newest commit and moves only forward, by pushing the stored image again: `gcloud` would need the right to delete tags. Deployments use the image's fixed digest, never a tag. `up` looks up
`main`; if it is missing, Terraform stops while planning, before anything is created (AC-16). A clean-up rule of the image store
keeps the newest 5 per service. Google documents that Cloud Run keeps its own copy of an image that is in use, so clean-up cannot
break what runs. *Not used:* tags that the store itself locks; Google cannot clean up such a store.

**§3 Sign-in.** `base` gets a Workload Identity pool for GitHub. Its condition compares the **numbers** of repository and owner,
which nobody can take over by renaming, `ref == refs/heads/main`, and the event: a push or the manual button. A pull request has
another `ref` and is refused; `pull_request_target` has this `ref`, and is refused because of the event.

**§4 Rights of `sa-deployer`.** Google's ready-made role *Cloud Run Developer* can also create and delete services and open a shell in a
running worker. We define a smaller role: read and update services, workers and jobs, run a job, read the result. In addition: write to the one
image store, and *act as* the five service identities, which Google requires for deploying. LLD 4.10 is changed first.

**§5 One script, `infra/deploy.py`.** Standard library only, like `status.py`; it calls `gcloud`. The same command works on GitHub and
on your computer:

1. Is the platform up? Asked by listing, so "not there" and "could not ask" are different. Down: say so and end green (AC-7).
2. Is the version that runs newer than this commit? Then stop, green (AC-13). GitHub also runs only one deployment per service at a time.
3. claims-api and adjudicator: point the migration job to the new image, run it, wait. Failure: stop, nothing else has changed (AC-10).
4. Create the new version **without** giving it traffic. (T066: Cloud Run checks its start only in step 5, before the first request.)
5. Give it all traffic, or all instances of a worker. If step 4 or 5 fails, everything changed so far goes back, and the run fails.
   For claims-api this covers the API and claims-worker together; the worker is switched first, because it can still fail.

`rollback <service>` returns to the ready version before the one that runs. Tables are not changed back (AC-14).

**§6 Start checks.** Cloud Run asks each new version itself, for at most 60 seconds: web and ai-pre-adjudication `/health/live`, claims-api
`/health/ready`, which also asks the database.

The workers have no address, and today they say `ready` **before** they reach Kafka. So eventkit gets a small addition: when the
database has answered and Kafka has given every consumer its place in its group, it opens a port inside the container (`READY_PORT`).
Cloud Run checks that port for at most 120 seconds (AC-12). It does not stop a faulty worker, though (S1): after 5 minutes it reports
success. So `deploy.py` creates the version with `--no-promote`, reads the name that Cloud Run gave it, starts the switch with `--async`, and watches
`Active` and `MinInstancesProvisioned` of that version for 2 minutes. Not `True` by then: it puts the old version back and fails. Without the setting nothing changes, so the local platform stays as it is.
*Not used:* reading the logs, which would give GitHub access to all logs.

**§7 Workflows.** The check job of each service stays as it is, read-only, with the same name, so the rule on `main` stays valid. A
second job follows only for a push to `main`, when the first passed and the service was affected. It calls a shared `deploy.yml`, the only
place with the right to sign in. `release.yml` adds the button: deploy or roll back one service by hand. Before
the button deploys, it runs the check, so no unchecked image is stored; a rollback does not wait for it.

Deployments of one service wait for each other with `queue: max`. By default GitHub keeps only one waiting run and cancels the one before
it, so an older commit with a slow check could have replaced a newer one (AC-13).

**§8 Nothing private in public logs.** Project ID and number are stored as GitHub *secrets*, although they are not passwords, because
GitHub then hides them in logs. `deploy.py` prints service names and commits, and not the raw output of `gcloud`.

**§9 First start, in order.** Terraform: databases → migration jobs, run once and waited for → the three services together, and
after Kafka the workers. `kafka=false` also leaves out the workers. The public web values come from the state of `base`. Addresses are
Cloud Run's predictable ones, known before the services exist.

**§10 Real runs, cheap first.** Each has its own go-ahead:

| Run | What | Cost |
| --- | --- | --- |
| R1 | Spikes S1 and S2, everything deleted afterwards | Cents |
| R2 | `base` again; first push; platform down; refused sign-in from another branch | About $0 |
| R3 | Up without Kafka: web, claims-api, ai-pre-adjudication | About $0.02 per hour |
| R4 | Complete up; a push; a faulty version; rollback; down, the same day | About $0.30 per hour |

The faulty versions are deployed with `deploy.py` from your computer, so no broken commit reaches `main`.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `docs/gcp/03-low-level-design.md` 4.9, 4.10, 4.18 | modify, **first** | Start checks, the smaller role, new kinds of resources |
| `infra/terraform/base/github.tf`, `main.tf`, `variables.tf` | new, modify | §3, §4, clean-up rule |
| `infra/terraform/demo/services.tf`, `workers.tf`, `migrations.tf`, `images.tf` | new | §1, §2, §9 |
| `infra/terraform/demo/outputs.tf`, `variables.tf` | modify | Web address, cost with workers |
| `infra/terraform/*/tests/*.tftest.hcl` | new, modify | Fast tests with the stand-in |
| `infra/deploy.py`, `tests/repo/test_deploy.py` | new | §2, §5 |
| `infra/status.py`, `tests/repo/test_status.py` | modify | Only if AC-20 shows a gap; it already lists services, workers and jobs |
| `shared/eventkit/eventkit/ready.py`, `consumer.py`, tests, README | new, modify | §6 |
| `services/adjudicator/adjudicator/service.py`, `services/claims-api/claims_api/worker.py`, tests, READMEs | modify | §6 |
| `.github/workflows/deploy.yml`, `release.yml` | new | §7 |
| `.github/workflows/{web,claims-api,adjudicator,ai-pre-adjudication,check}.yml` | modify | Second job; tell it whether the service was affected |
| `tests/repo/test_workflows.py`, `test_terraform.py` | modify | New rules below |
| `docs/gcp/02`, `04`, `06`, figure 22, `specs/architecture.md`, `specs/memory/` | modify | AC-21 |

## Data Structures & Interfaces

```
python infra/deploy.py store    <service> <commit>     build is done; push the image, move `main` forward
python infra/deploy.py deploy   <service> <commit>     §5; exit 0 done or platform down, 1 failed and put back
python infra/deploy.py rollback <service>              to the version before
<service> = web | claims-api | adjudicator | ai-pre-adjudication        claims-api includes claims-worker
```

```python
# infra/deploy.py: decisions are pure functions; only Tools talks to the outside, and tests replace it
def next_step(running: list[set[str]], wanted: str, is_ancestor: Callable[[str, str], bool]) -> Step: ...  # per part
def previous(parts: list[tuple[list[Revision], str]]) -> list[Revision] | None: ...  # good in all parts


# shared/eventkit/eventkit/ready.py
class Ready:
    """Opens READY_PORT once every named part has reported and the database answers; without the setting: nothing."""

    def done(self, part: str) -> None: ...
    async def run(self, stop: asyncio.Event) -> None: ...  # asks the database itself; parts are the consumers
```

```hcl
# base/variables.tf; values in the ignored local.auto.tfvars
variable "github_repository_id" { type = string }
variable "github_owner_id"      { type = string }

# demo: Terraform leaves these to the deployment
lifecycle { ignore_changes = [template[0].containers[0].image, template[0].labels, traffic, client, client_version] }   # workers: instance_splits
```

GitHub secrets, set once by the user: `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`.

## Techniques

- **Sign-in action:** `google-github-actions/auth`, by Google, fixed to a commit (v3.1.0). `gcloud` is already on GitHub's machines.
- **The tested code is what is stored:** the deploy job builds the same commit with `docker compose build`, as the check does.
  Extra build records are switched off (`BUILDX_NO_DEFAULT_ATTESTATIONS`; Compose on GitHub is too old for `--provenance`), because each would count as an image in the clean-up rule.
- **`gcloud` on this computer** picks the separately installed Python 3.14 and then cannot load the commands that change worker pools.
  With its own Python they load. `deploy.py` sets `CLOUDSDK_PYTHON` itself. `status.py` is not affected: checked on 2026-12-22.
- **Tables:** migrations only add (LLD 4.14), so the version before still works after a rollback.

Checked on 2026-12-22 in the installed provider and `gcloud`: worker pools with start checks, instance splits and `--no-promote`; jobs that
run once when created; the clean-up rule; looking up an image by tag. In Google's documentation: "keep" wins over "delete" in
clean-up rules, and numeric IDs are recommended for GitHub.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-2 | `base/tests/github.tftest.hcl`: condition, no key; `test_workflows.py`: only `deploy.yml` may sign in; R2 | unit, manual |
| AC-3 | `github.tftest.hcl`: exactly these rights; R2: one refused read of a secret | unit, manual |
| AC-4 | `test_deploy.py`: prints no project values; R4: logs searched | unit, manual |
| AC-5, AC-6 | `test_deploy.py`: no overwriting; `test_workflows.py`: after the check, only if affected; R2 | unit, manual |
| AC-7 | `test_deploy.py`: down, and "could not ask"; R2 | unit, manual |
| AC-8 | `github.tftest.hcl`: the rule; R4: number of images, after about a day | unit, manual |
| AC-9, AC-14 | R4, times recorded | manual |
| AC-10, AC-11, AC-12 | `test_deploy.py`: order, stop, put back; eventkit `test_ready.py`; `services.tftest.hcl`: limits of the checks; R4 | unit, manual |
| AC-13 | `test_deploy.py`: older commit; `test_workflows.py`: one at a time per service | unit |
| AC-15 | R4: start times before and after | manual |
| AC-16, AC-17 | `services.tftest.hcl`, `workers.tftest.hcl` against LLD 4.9, 4.10, 4.16; missing image; R4 | unit, manual |
| AC-18 | `services.tftest.hcl`: who may call; R3 | unit, manual |
| AC-19 | `services.tftest.hcl`: ignored fields; R4: plan after a deployment | unit, manual |
| AC-20 | `test_status.py`; R4 | unit, manual |
| AC-21 | Reviewed by the user | manual |

Slow faults (Kafka or the database fails during a deployment) are listed under 045.

## Risks & Mitigations

- **S1, answered 2026-12-22: a failed start check of a worker leaves the old version running for only 5 minutes.** Then Cloud Run switches to
  the faulty version and `gcloud` ends with 0. `deploy.py` watches the version itself (§6); putting the old one back took 12 s, and
  the old worker was never stopped.
- **`up` can end green with a faulty worker,** for the same reason, because Terraform probably relies on the same answer. The guide says
  to check the log after `up`; T064 checks it.
- **S2, answered 2026-12-22: the smaller role is enough** for every `gcloud` command of §5, and a private service accepts its predictable
  address in the token. Storing an image was not part of the spike; T061 shows it.
- **New rights need minutes to spread.** In the spike a new right to call a service still gave 403 after 40 seconds. Right after `up`, the
  adjudicator can be refused for a while.
- **Who can change `main` can change what runs.** A deployed image can read its own service's secret; that is unavoidable. Protection: only
  `main`, only the owner, all data fictional.
- **A push during `up`.** A part may not exist yet and is skipped. The guide says: wait for `up`, or press the button afterwards.
- **A rollback lasts only until the next push or the next `up`,** because `main` still holds the faulty change. The guide says to revert it.
- **The gate gets slower.** Now 6 seconds of 10. Measured after each group of tests.
- **Forgotten parts after R1 to R4.** Every run ends with `status`.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Approved 2026-12-22. LLD 4.10 is changed before the code |
| II. Test-gated delivery | ✅ | Decisions are pure functions; stand-in for `gcloud`; real runs recorded |
| III. Small dependencies | ⚠️ | One new GitHub action, by Google (P1). No new Python package |
| IV. Memory maintained | ✅ | D-044: Terraform creates, GitHub changes the image; D-045: smaller role |
| V. Services independent | ✅ | Each is deployed and rolled back alone; proof for NFR-6 |
| VI. Events never lost | ✅ | Stopping a worker repeats events, never skips them; unchanged |
| VII. AI reports, rules decide | – | Not touched |
| VIII. Local first, cost aware | ✅ | Local platform unchanged; `down` and `status` cover the new parts |
| IX. Secure and fictional | ✅ | No keys; few rights; project values hidden in public logs |
| X. Asynchronous Python | ✅ | The ready port uses `asyncio` |

The feature touches two services and eventkit. No contract changes. eventkit comes first, as its own change (§6).

## Decided by the User (2026-12-22)

- **P1** The action `google-github-actions/auth` is added.
- **P2** A smaller role of our own in place of *Cloud Run Developer* (D-045).
- **P3** eventkit and both workers change, so that "ready" means "connected".
- **P4** The spikes of R1 come first.
