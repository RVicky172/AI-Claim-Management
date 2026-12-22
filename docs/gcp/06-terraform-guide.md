# Terraform in this project: learning and command guide

For anyone who is new to Terraform or to this project: why we use it, what our code does, every command you need, and how
Kafka is set up with it. The short operating instructions are in [infra/terraform](../../infra/terraform/README.md); what is
created, and with which settings, is in [LLD 4.18](03-low-level-design.md#418-resources-and-their-life).

| I want to | Go to |
| --- | --- |
| Understand it | [Why Terraform](#why-terraform), [The ideas](#the-ideas), [Our code](#our-code) |
| Try it on my computer, free | [Commands without Google Cloud](#commands-without-google-cloud) |
| Look at Google Cloud, or change it | [Commands that only read](#commands-that-only-read), [Commands that change Google Cloud](#commands-that-change-google-cloud) |
| Create Kafka | [Set up Kafka](#set-up-kafka) |
| Change the code | [Change something safely](#change-something-safely) |

## Why Terraform

The platform needs about 50 parts on Google Cloud: databases, Kafka, identities, rights, secrets. We create the expensive ones
for a demo and delete them the same day. By hand that is slow, and one forgotten Kafka cluster costs $167 a month.

With Terraform we **describe in files what should exist**. Terraform compares that with what does exist, shows the difference,
and makes it so.

| Question | Clicking in the console | `gcloud` scripts | Terraform |
| --- | --- | --- | --- |
| Do I see the changes first? | No | No | Yes, `plan` |
| Can I repeat it safely? | No | Only with extra code | Yes, it changes only what differs |
| Does it know what to delete? | No | You write it yourself | Yes, `destroy` |
| Can others review it? | No | Yes | Yes, and it can be tested |

The decision and the alternatives: D-042 in [decisions](../../specs/memory/decisions.md).

## The ideas

| Word | Meaning | Here |
| --- | --- | --- |
| **Resource** | One thing that Terraform creates | `google_managed_kafka_cluster.claims` |
| **Data** | Something that it only reads | The project's number |
| **Provider** | The plug-in that talks to a system | `google`; `random` for passwords |
| **Variable** | A value given from outside | `project_id`, `region`, `kafka` |
| **Output** | A value shown at the end | `kafka_bootstrap` |
| **Plan** | The list of changes. Changes nothing. | `+` create, `~` change, `-` delete, `-/+` delete and create again |
| **Apply**, **destroy** | Make the changes; delete everything in this folder | "Up" and "down" |
| **State** | Terraform's list of what it created | In a private bucket, never in Git |
| **Lock** | Only one run at a time may change the state | Set and removed automatically |
| **Lock file** | Fixes the exact provider versions | `.terraform.lock.hcl`, in Git |

The order does not matter in the files. Terraform sees that a topic uses the cluster, so it creates the cluster first.

## Our code

Two folders with separate states, because their parts live for different times:

![Free parts always exist; billed parts exist only between up and down](diagrams/24-up-and-down.svg)

| | `infra/terraform/base` | `infra/terraform/demo` |
| --- | --- | --- |
| Life | Created once and kept | Up before a demo, down after it |
| Contains | APIs, identities, roles, image store, sign-in, BigQuery dataset | Kafka, databases, secrets, document buckets, services, workers, virtual machine |
| Cost | About nothing | About $0.32 per hour |
| Measured on 2026-12-22 | 43 resources | Without services: 22 resources, up about 29 minutes, down 8. With services but without Kafka: 25, up 11 minutes, down 2.5 |

| File | Content |
| --- | --- |
| `versions.tf` | Versions of Terraform and providers, and where the state is kept |
| `variables.tf`, `outputs.tf` | Values in and out |
| `base/main.tf`, `base/github.tf`, `base/bigquery.tf`, `base/users.tf` | The base: foundation, sign-in of GitHub, results of the AI, right of claims-api to manage users |
| `demo/kafka.tf`, `demo/database.tf`, `demo/bucket.tf` | One file per topic of the demo |
| `demo/machine.tf`, `demo/data-uploader.sh.tftpl` | The virtual machine of data-uploader and the script it runs at every start |
| `tests/*.tftest.hcl` | Tests with a stand-in for Google Cloud |
| `local.auto.tfvars`, `../local.tfbackend` | Your project ID and state bucket. On your computer only; Git ignores them. |

Rules that tests enforce: no password in the state, no service account keys, no project ID in the repository, and rights are only
added, never replaced.

## Before you start

- **Terraform** 1.11 or later: `terraform version`. Install it from
  [HashiCorp](https://developer.hashicorp.com/terraform/install).
- **Nothing else** for the free commands: no Google account and no Docker.
- For Google Cloud: the [account setup](01-account-and-cli-setup.md) and
  [connecting Terraform](../../infra/terraform/README.md#once-connect-terraform-to-your-project), once.

Run every command from the repository root. `-chdir=FOLDER` tells Terraform which folder to use. **In PowerShell keep the quotes**
around such arguments; in Git Bash they do no harm.

## Commands without Google Cloud

**Free and safe.** They need no account and change nothing outside your computer.

First time only: download the providers. If the connection is closed, run it again; that is known here.

```powershell
terraform "-chdir=infra/terraform/base" init "-backend=false"
terraform "-chdir=infra/terraform/demo" init "-backend=false"
```

Already connected to the state bucket? Then skip this step.

| Goal | Command |
| --- | --- |
| **All checks at once** | `python scripts/check.py terraform` |
| Format the files | `terraform fmt -recursive infra/terraform` |
| Only show wrong format | `terraform fmt -check -recursive -diff infra/terraform` |
| Is the code valid? | `terraform "-chdir=infra/terraform/demo" validate` |
| Run the tests | `terraform "-chdir=infra/terraform/demo" test` |
| Run one test file, on Windows | `terraform "-chdir=infra/terraform/demo" test "-filter=tests\kafka.tftest.hcl"` |
| Which providers are used? | `terraform "-chdir=infra/terraform/demo" providers` |
| All options of a command | `terraform plan -help` |

With `-filter`, look at the number of tests. With `/` instead of `\` on Windows, Terraform finds no test and still says
`Success! 0 passed`.

**What cannot be tried locally:** Terraform creates nothing on your computer. The tests check our code, not Google. The local
platform with its own Kafka and databases is Docker Compose, not Terraform:

```powershell
docker compose up --build --wait    # start everything locally, free
docker compose down                 # stop it
```

See the [local development guide](../local/01-development-and-testing.md).

## Commands that only read

They need the Google sign-in and the connection to the state bucket. They create and delete nothing.

| Goal | Command |
| --- | --- |
| **What runs, and what does it cost?** | `python infra/status.py` |
| What would `apply` change? | `terraform "-chdir=infra/terraform/demo" plan` |
| The same without Kafka | `terraform "-chdir=infra/terraform/demo" plan "-var=kafka=false"` |
| What would `destroy` delete? | `terraform "-chdir=infra/terraform/demo" plan -destroy` |
| What did Terraform create? | `terraform "-chdir=infra/terraform/base" state list` |
| Details of one resource | `terraform "-chdir=infra/terraform/base" state show google_artifact_registry_repository.claims` |
| Output values | `terraform "-chdir=infra/terraform/demo" output` |

`status` asks Google; `state list` shows only what Terraform remembers. To be sure that nothing costs money, use `status`.

## Commands that change Google Cloud

| Goal | Command | Cost |
| --- | --- | --- |
| Create or update the base | `terraform "-chdir=infra/terraform/base" apply` | About nothing |
| **Up**, without Kafka | `terraform "-chdir=infra/terraform/demo" apply "-var=kafka=false"` | About $0.02 per hour |
| **Up**, complete | `terraform "-chdir=infra/terraform/demo" apply` | About $0.32 per hour |
| **Down** | `terraform "-chdir=infra/terraform/demo" destroy` | Ends the cost |

Each shows its changes and waits. **Read the last line of the list, `Plan: … to add, … to change, … to destroy`, before you type
`yes`.** Any other answer cancels.

- Never use `-auto-approve`: it skips that question.
- Down deletes all claims, documents and events for ever.
- `apply "-var=kafka=false"` **deletes** a Kafka cluster that is running.
- Never run `destroy` in `base`. Services and sign-in depend on it, and it costs nothing.

To apply exactly the list that you have read, save it. The file is ignored by Git; delete it afterwards.

```powershell
terraform "-chdir=infra/terraform/demo" plan "-out=demo.tfplan"
terraform "-chdir=infra/terraform/demo" apply demo.tfplan    # does not ask again
```

## Set up Kafka

**On your computer, free.** Use this for daily work:

```powershell
docker compose up --build --wait
```

Kafka and its seven topics are then ready. Look at them in Kafka UI: [http://localhost:8085](http://localhost:8085).

**On Google Cloud, about $0.23 per hour for Kafka:**

1. Nothing may be running: `python infra/status.py`
2. Look: `terraform "-chdir=infra/terraform/demo" plan`
3. Up: `terraform "-chdir=infra/terraform/demo" apply`, read, `yes`. Wait about 30 minutes.
4. Check: `gcloud managed-kafka topics list claims-kafka --location=us-central1`
5. The address for the services: `terraform "-chdir=infra/terraform/demo" output kafka_bootstrap`
6. Down, the same day: `terraform "-chdir=infra/terraform/demo" destroy`
7. Must say `Nothing is running.`: `python infra/status.py`

What Kafka is, what each line of `kafka.tf` means, all checks and problems: [Kafka guide](05-kafka-guide.md).

## Change something safely

Example: keep events for 3 days instead of 7.

1. Update the [LLD](03-low-level-design.md) first: the design leads, the code follows.
2. Change or add a test in `demo/tests/`, and see it fail.
3. Change the code. For topics, change `infra/local/create-topics.sh` too, so that local and cloud stay the same.
4. Run `python scripts/check.py terraform`.
5. Run `plan` and read every line. `-/+` means that something is deleted and created again, **with its data**.
6. `apply`, then `plan` again. It must say `No changes.` The tests cannot show this, only the real project can.

## State: three rules

1. Never edit it by hand, and never commit it.
2. Never delete the state bucket while a demo is up. Terraform would forget what it has to delete.
3. Do not change in the console what Terraform created. The next `apply` would undo it.

## Common problems

| What you see | What to do |
| --- | --- |
| `An existing connection was forcibly closed` during `init` | Run it again, several times if needed |
| `Backend initialization required` | Connect Terraform: [infra/terraform](../../infra/terraform/README.md#once-connect-terraform-to-your-project) |
| It asks for `project_id` | `local.auto.tfvars` is missing: same link |
| `could not find default credentials` | `gcloud auth application-default login` |
| PowerShell: `Too many command line arguments` | Put quotes around the argument |
| `plan` shows a change each time | Google reports a setting that the code does not mention. Add it to the code. |

Errors during `apply` or `destroy`, and state locks: [when something goes wrong](../../infra/terraform/README.md#when-something-goes-wrong).

## Learn more

- [Terraform documentation](https://developer.hashicorp.com/terraform/docs) and the
  [Google provider](https://registry.terraform.io/providers/hashicorp/google/latest/docs)
- In this project: [up and down, and why](02-high-level-design.md#311-up-and-down-what-exists-when),
  [every resource](03-low-level-design.md#418-resources-and-their-life), [deployment guide](04-deployment-guide.md)
