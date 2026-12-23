# 5. Google Cloud deployment guide

> **Status (2026-12-23):** up, deployment by GitHub and down work. The complete platform ran on Google Cloud on 2026-12-23 and was
> deleted after the demo. Not built yet: the load test (5.8). Do not execute resource-changing commands without the user's approval.

## 5.1 Cloud environment

The platform uses Cloud Run, one virtual machine for data-uploader, Managed Service for Apache Kafka, Cloud SQL, Cloud
Storage, BigQuery, Firebase Authentication and Gemini. The service roles and data flow are in the [HLD](02-high-level-design.md); service settings and identities
are in the [LLD](03-low-level-design.md).

For local development and testing, use the [local track](../local/README.md); it does not require Google Cloud.

## 5.2 Before you start

Complete the [account and CLI setup](01-account-and-cli-setup.md) first. Validate the
application locally first, as described in the [local development guide](../local/01-development-and-testing.md).

## 5.3 Create the cloud resources

Finish the [account setup](01-account-and-cli-setup.md) first. Everything else is Terraform code in `infra/terraform/`. Every
change is shown first and waits for you to type `yes`.

```bash
terraform -chdir=infra/terraform/base apply    # once; costs nothing
python infra/status.py                         # what is running and its cost per hour; changes nothing
```

**When the base has changed, apply it again before the next up.** The base holds the identities, their rights and the BigQuery dataset;
if one is missing, `demo` stops with an error. Look at the plan first: it must only add things, and change or destroy nothing.

What each folder creates is listed in the [LLD 4.18](03-low-level-design.md#418-resources-and-their-life). How to
connect Terraform to your project, and what to do after an error: [infra/terraform](../../infra/terraform/README.md). The
keyless GitHub sign-in is part of the base.

The dataset stays when the demo is deleted. Terraform refuses to delete its tables. To give up the results on purpose, set `deletion_protection` in
`base/bigquery.tf` to `false` and apply, then remove the tables.

## 5.4 Deploy a service

Terraform creates every service with its size, identity, settings and rights: `services.tf` and `workers.tf` in `infra/terraform/demo`. A deployment changes only the image.
Normally GitHub does it ([5.5](#55-cicd-with-github-actions)). The same from your computer, for a commit that is on `main`:

```powershell
$COMMIT = git rev-parse HEAD
docker compose build claims-api
python infra/deploy.py store claims-api $COMMIT     # stores the image
python infra/deploy.py deploy claims-api $COMMIT    # runs it, if the platform is up
```

`deploy` first runs the migration job, then starts the new version without traffic, and gives it the work. If its start check fails, the old version comes back.

**data-uploader is different.** It runs on a virtual machine, not on Cloud Run, so nothing deploys to it. GitHub only stores its image; the next `up` replaces the
machine with one that runs the newest image. The disk with its database stays. While the machine is replaced, claims wait in Kafka. How it starts:
[LLD 4.9](03-low-level-design.md#49-cloud-run-settings).

## 5.5 CI/CD with GitHub Actions

![CI/CD: pull request checks, then build, migrate, deploy with no traffic, start check and send traffic](diagrams/22-ci-cd.svg)

**Checks, before merging** (the first three boxes; files in `.github/workflows/`)

- One small workflow per service, one for `shared/eventkit`, one for Terraform, and one for the repository checks, which run for
  every change. All call `check.yml`, which runs `python scripts/check.py <name>` and `docker compose build <name>`, the same
  commands as locally.
- Every workflow starts, but checks its service only if something it depends on changed: its own folder, or the shared
  folders listed in its file. Otherwise it passes at once. If it did not start at all, GitHub would wait for its result
  for ever and block the merge.
- They start for a pull request into `main` and for a push to `main`. The checks may only read the repository, and use no
  secret. They do not store the image.
- A rule on `main` blocks merging a pull request until all required checks pass. The repository admin may bypass it and push
  directly; the checks then run after the push.
- Measured on 2026-12-22, one run each, without stored downloads: `web` 51 s, `claims-api` 41 s, `ai-pre-adjudication`
  34 s, `adjudicator` 32 s, `eventkit` 18 s, repository checks 16 s, `terraform` 21 s. An unaffected project takes 5 to 10 s.
- Integration and end-to-end tests do not run here yet; feature 045 decides.

**Deployment, after merging**

Measured on 2026-12-23: the button with `all` checked and deployed the whole application, workers included, in 3 min 9 s.

- After a push to `main`, the workflow of each affected service goes on when its check has passed: it calls `deploy.yml`, which builds the
  image, stores it under its commit and deploys it. While the platform is down, it only stores the image and ends green.
- **The button** `release.yml`: Actions → release → Run workflow. It deploys one service, or with `all` the whole application in one go, at the
  newest commit of `main`, or rolls it back. With `all`, nothing is deployed until every check has passed. Use it after a push that came while `up` was still running.
- One deployment per service runs at a time; others wait. If an older commit comes last, it is not deployed.
- GitHub signs in with a short-lived token through Workload Identity Federation. No key is stored. Only `deploy.yml` does this. It
  needs two repository secrets, `GCP_PROJECT_ID` and `GCP_PROJECT_NUMBER`: not passwords, but GitHub hides secrets in its public logs.
- Worker pools have no address. A new version counts as deployed when it is connected to Kafka and its database
  ([start checks](03-low-level-design.md#49-cloud-run-settings)).
- data-uploader: the workflow and the button only store its image, and say so. There is no rollback for it: revert the change on `main`, then run `up`.
- Migrations only add things. Remove a column one release after the code stops using it, so rollback stays possible.

**Follow a deployment.** GitHub → Actions → the run of your service. The job *check* comes first, then *deploy* with the steps *Build the image*, *Store the image* and *Deploy*.
The last line says what happened: `... runs`, or that the platform is down and the image is only stored. In the terminal: `gh run watch`.

**When it fails**

| Where it stops | What it means | What to do |
| --- | --- | --- |
| *check* | A test, format or type is wrong, or the image cannot be built. Nothing was stored or deployed. | Run `python scripts/check.py <service>`, repair, push again |
| The sign-in to Google | The run is not on `main`, or a repository secret is missing | Start it on `main`; compare the two secrets above |
| *Deploy*, while the tables are updated | The migration failed. The old version goes on. | Read the log of the job in the console: Cloud Run → Jobs |
| *Deploy*, `put back to ...` | The new version did not start or did not connect. The old one works again. | Read the log of the new version in the console, repair, push again |
| *Deploy*, `COULD NOT PUT BACK` | The old version is not running again | Now, by hand: Cloud Run console → the service → give all traffic to the version named in the message |

Roll back a service with the button, or from your computer. claims-api and claims-worker go back together; tables are not changed back:

```bash
python infra/deploy.py rollback claims-api
```

A rollback lasts until the next deployment or the next `up`, because `main` still holds the faulty change. Revert that change too.

**Good to know:** federation trusts the numbers of the repository and its owner, not their names
([LLD 4.10](03-low-level-design.md#410-identities)). Some repository settings can be changed only by the owner account.
A workflow's manual **Run** button appears only once its file is on the default branch.

## 5.6 Demo day

For a demo, follow the shorter [demo guide](08-demo-guide.md). This section holds the details.

Two steps (feature 032). Step 1 creates everything and checks one service after the other. Step 2 deploys the whole application in one go.

| When | What |
| --- | --- |
| 1 hour ahead | `up`. Kafka needs about half an hour of it, so start early. |
| While Kafka is being created | Check web, claims-api, ai-pre-adjudication and the sign-in |
| When `up` has ended | Check the workers, then submit a sample |
| Before the audience arrives | Step 2, only if `main` has changed since `up` |
| The same evening | `down` |

### Step 1: create everything, then check one service after the other

```powershell
terraform "-chdir=infra/terraform/base" apply     # only if the base has changed; about a minute
terraform "-chdir=infra/terraform/demo" apply     # up: Kafka and everything else, side by side
```

**Do not start Kafka alone first.** Terraform locks its list of resources while it waits for Kafka, so nothing else could be created during that half hour.
A complete `up` creates the rest meanwhile. Topics are code in `kafka.tf`: to add one later, change the file and run `up` again. The cluster stays.

Check in this order, because each part needs those before it:

| # | Part | How | Right answer |
| --- | --- | --- | --- |
| 1 | web | Open the address from `terraform "-chdir=infra/terraform/demo" output web_url` | The sign-in page |
| 2 | claims-api and its database | Open `/health/ready` at the address of claims-api (Cloud Run → claims-api) | `200` |
| 3 | ai-pre-adjudication | Open `/health/live` at its address in the browser | `403`: only data-uploader may call it |
| 4 | Sign-in and users | Sign in as admin ([5.10](#510-test-users-on-google-cloud)) → **Users** → create a claimant; sign in as that person in a private window | *My claims* opens |
| 5 | Kafka | Managed Service for Apache Kafka → Clusters → claims-kafka | 7 topics |
| 6 | claims-worker, adjudicator | Cloud Run → Worker pools → Logs | `connected` |
| 7 | data-uploader | The command below | `data-uploader started` |
| 8 | All together | Submit sample 01 as a claimant | *Approved* within a minute or two |
| 9 | BigQuery | View `results` in `pre_adjudication` | One row for the claim |

### Step 2: deploy the whole application in one go

GitHub → Actions → **release** → Run workflow → service `all`, action `deploy`. Or:

```powershell
gh workflow run release.yml -f service=all -f action=deploy
gh run watch
```

It checks all five services at the newest commit of `main`. If every check passes, it stores the images and deploys web, claims-api with claims-worker,
adjudicator and ai-pre-adjudication side by side, tables included. A service that already runs this commit is left alone. For data-uploader it only
stores the image; run `up` again to replace its machine. Do not choose `all` for a rollback: data-uploader cannot be rolled back, so that run ends red.

### Down

```powershell
terraform "-chdir=infra/terraform/demo" destroy    # the same day, about 12 minutes
python infra/status.py                             # must show that nothing is left
```

| Stays after down | Is deleted |
| --- | --- |
| All users, also those an admin created on the page *Users*, with password and role | Claims, documents, outcomes |
| The AI's results in BigQuery | The history of access changes |
| Images, identities | Kafka with all events, both databases, the virtual machine |

### Details

**Check data-uploader after up.** Terraform reports the machine as created before its script has run. The output must contain
`data-uploader started`; a few lines of the system may follow:

```powershell
gcloud compute instances get-serial-port-output data-uploader-vm --zone=us-central1-a
```

| What you see | What to do |
| --- | --- |
| `failed, trying again in 5 seconds: docker pull`, again and again | It cannot fetch an image: the right on the image store is missing, or the private access of the subnet is off |
| `cannot read the disk of the database` | The script stops on purpose, so that it never formats a disk with data. Look at the disk in the console. |
| It started, but claims stay `SUBMITTED` | Look at its log. A `401`, `403` or `404` from the agent means that a right or an address is wrong; claims wait and are not lost. |
| You need to look inside | `gcloud compute ssh data-uploader-vm --zone=us-central1-a --tunnel-through-iap`, then `docker ps` and `docker logs data-uploader` |

![Free parts always exist; billed parts exist only between up and down](diagrams/24-up-and-down.svg)

Down does not wait for unread events. It deletes Kafka, databases, services, workers, the virtual machine, secrets and documents. Nothing can be
brought back, so note what you need first. Only the AI's results in BigQuery stay. If it reports an error, run it again, then `status`.

**What to show, and where**

| Show | Console page |
| --- | --- |
| Submit sample 01 in the web app | The app's URL; sign in as a [test user](#510-test-users-on-google-cloud) |
| File stored under the claim ID | Cloud Storage → Buckets |
| Event and consumer groups | Managed Service for Apache Kafka → Clusters → Topics / Consumer groups |
| Services and worker pools with logs | Cloud Run |
| data-uploader's machine: running, no external IP | Compute Engine → VM instances |
| The copies of the documents | Cloud Storage → the bucket ending in `-data-uploader-documents` |
| What the AI found, and each step of the agent | BigQuery → `pre_adjudication` → view `results`, table `agent_steps` |
| One claim across all services | Logging → Logs Explorer, by claim ID |
| Time spent in each step | Trace → Trace explorer |
| Both databases of the main platform | Cloud SQL → Cloud SQL Studio |
| Cost so far | Billing → Reports |

Then submit sample 03 (rejected), 05 (needs review) and 07 (prompt injection). To show resilience, set the adjudicator
to 0 instances, submit claims, watch lag grow, and set it back to 1. The same works with the AI side: stop the virtual machine, submit claims, start it
again (`gcloud compute instances stop` and `start`, with `data-uploader-vm --zone=us-central1-a`). Claims stay `SUBMITTED` meanwhile.

## 5.7 If Managed Kafka is not available

Run the same `apache/kafka` container on one small Compute Engine VM in the same VPC, with no public IP, and change
only `KAFKA_BOOTSTRAP` and the security setting. Services do not change. One VM is a single point of failure and you
maintain it yourself, which is acceptable for a demo only. Check the VM price in the
[calculator](https://cloud.google.com/products/calculator) first.

## 5.8 Load test (feature 041, not built yet)

k6 in Docker, first locally, then against Cloud Run with the fake AI provider so the test measures our system and not
Gemini quota: 20 requests per second for 5 minutes, then 200 claims in one minute. Record p95 latency, instance count,
database connections, peak lag and the time to clear it, with 1 and then 3 adjudicator instances.

## 5.9 Finish the project

```powershell
gcloud projects delete $PROJECT_ID
```

This removes every resource in the project and stops all its cost.

## 5.10 Test users on Google Cloud

Nobody can sign up on the public website. One command creates the same five fictional users as locally, one or two for every role;
who they are: [Users 7.5](../shared/03-users-and-access.md#75-test-users). They cost nothing. You need the
[account setup](01-account-and-cli-setup.md) and the base from 5.3. The platform may be down.

**Create them, once**

```powershell
python infra/cloud_users.py create
```

It shows the project and what it will do. Check the project, then type `yes`. Any other answer changes nothing. You can
repeat the command: it creates what is missing, sets back changed roles, and keeps the passwords.

**Find the passwords.** They are never shown on the screen, only written to a file on your computer. Git ignores it. Never send or
commit it, because the website is public.

```powershell
notepad .local/cloud-users.json
```

**Sign in.** The platform must be up (5.6). This shows the address of the website:

```powershell
terraform "-chdir=infra/terraform/demo" output web_url
```

Open it and enter an email address and its password from the file. Adjudicators and the admin also see **Review claims** on the left,
the admin also **Users** and **Failed events**; claimants do not. If claims do not load right after up, wait a few minutes and reload.

**New passwords, or remove the users.** Both show their steps first and wait for `yes`.

| Goal | Command | What happens |
| --- | --- | --- |
| New passwords for all five | `python infra/cloud_users.py renew` | Old passwords stop working at once. Somebody who is signed in must sign in again within an hour. |
| Remove the five users | `python infra/cloud_users.py remove` | The five users and the password file are deleted. Other users stay, also those made on the page *Users*. |

Down does not remove the users, and their passwords stay the same.

**When something goes wrong**

| What you see | What to do |
| --- | --- |
| You lost the password file, or the command stopped halfway | Run `create` again. It sets new passwords where they are needed. |
| `you are not signed in` or `your sign-in is no longer valid` | `gcloud auth login` |
| `gcloud has no project` | [Account setup](01-account-and-cli-setup.md) |
| `cloud-users.json belongs to another project` | Choose the right project in `gcloud`, or move the file away |
| `another account already uses …` | Somebody created that address by hand. Remove it in the console: Identity Platform → Users |
| The website says that the email address or the password is wrong | Use `cloud-users.json`, not `users.json`, which is for the local platform |
