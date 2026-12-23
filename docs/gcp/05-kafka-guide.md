# Kafka on Google Cloud: learning and setup guide

For anyone who is new to Kafka or to this project. It explains what Kafka does here, then how to create, check, use and
delete it on Google Cloud. Design decisions live in the [LLD 4.15](03-low-level-design.md#415-managed-kafka); this guide
explains and applies them.

> **Cost warning:** the cluster costs about **$0.23 per hour, used or not**: $5.50 per day, $167 per month. Delete it the same
> day. The last command of every session is `python infra/status.py`, and it must say `Nothing is running.`

| I want to | Go to |
| --- | --- |
| Understand Kafka | [The ideas](#the-ideas), [Kafka in this project](#kafka-in-this-project) |
| Know what gets created | [What is created](#what-is-created) |
| Create it | [Create with Terraform](#create-with-terraform), or [by hand](#create-and-delete-by-hand) to learn the parts |
| Check that it works | [Check it](#check-it) |
| Delete it | [Delete everything](#delete-everything) |
| Solve a problem | [Common problems](#common-problems) |

## The ideas

Kafka is a shared, ordered logbook. One program writes an event, such as "claim 42 was submitted". Other programs read it when
they are ready. The writer does not wait for them, or even know them.

| Word | Meaning | Here |
| --- | --- | --- |
| **Event** | One fact that happened | "Claim submitted" |
| **Topic** | A named log for one kind of event | `claim.submitted.v1` |
| **Partition** | A part of a topic. Order is kept only inside one partition. | 3 per topic |
| **Key** | Decides the partition: the same key always goes to the same one | The claim ID, so events of one claim stay in order |
| **Offset** | The position of an event in its partition | Readers remember the last one they finished |
| **Producer**, **consumer** | A program that writes, a program that reads | claims-worker, adjudicator, data-uploader |
| **Consumer group** | Readers that share the work. Each group gets every event once. | `adjudicator`, `ai-feedback`, `claims-results` |
| **Lag** | Events written but not yet finished by a group | Growing lag means that readers are too slow or stopped |
| **Broker**, **cluster** | One Kafka server, and all of them together | Google runs them for us |
| **Replication** | Copies of each partition on several brokers | 3 copies: one broker may fail |
| **Retention** | How long events are kept, read or not | 7 days |
| **Dead letter** | An event that can never be processed, put aside | `claims.dead-letter.v1` |

Three consequences to remember:

- **Reading does not remove an event.** Several groups can read the same one, and it can be read again.
- **Three partitions mean at most three working readers per group.** A fourth would wait.
- **An event can arrive twice**, for example after a crash. Every reader must handle that; ours use
  [eventkit](../../shared/eventkit/README.md).

## Kafka in this project

![Kafka topics, producers and consumer groups](diagrams/04-events.svg)

| Topic | Written by | Read by group | Meaning |
| --- | --- | --- | --- |
| `claim.submitted.v1` | claims-worker | `adjudicator`, `data-uploader` | A claim is ready to be decided |
| `claim.pre-adjudicated.v1` | data-uploader | `ai-results` (adjudicator) | The AI's report |
| `claim.adjudicated.v1` | adjudicator | `claims-results` (claims-worker) | The outcome |
| `claim.reviewed.v1` | claims-worker | `ai-feedback` (adjudicator) | A person decided; compare it with the AI |
| `failed-event.changed.v1` | Every worker | `failed-event-list` (claims-worker) | An event failed for good, or was replayed, solved or discarded |
| `failed-event.action-requested.v1` | claims-worker | One group per worker, `…-actions` | An admin wants to replay or discard |
| `claims.dead-letter.v1` | Any reader | People and alerts | An event nobody could process |

**Why not call the other service directly?** If the adjudicator is down, a direct call fails and the claim is stuck. With Kafka
the event waits, and is processed when the adjudicator is back.

**The outbox.** A service saves its data and the event in one database transaction, and sends the event to Kafka afterwards.
So a crash never loses an event ([Integration 4.5](../systems/integration/README.md#45-event-processing)).

**Local and Google Cloud run the same code.** Only the settings differ:

| | Local | Google Cloud |
| --- | --- | --- |
| Who runs it | The `kafka` container | Managed Service for Apache Kafka |
| Brokers and copies | 1 and 1 | Several, 3 copies |
| `KAFKA_BOOTSTRAP` | `kafka:19092` | The cluster's address |
| `KAFKA_AUTH` | `none` | `google`: TLS and the service's Google identity |
| Who can connect | This computer | Only programs in the VPC with the right role |
| To look inside | [Kafka UI](../../infra/local/README.md#addresses) | The Google Cloud console |
| Cost | Free | About $0.23 per hour |

**Learn and test locally first.** It is free, and shows topics, events and lag in the same way.

## What is created

| Part | Settings | Why | Created by |
| --- | --- | --- | --- |
| API `managedkafka` | On | Allows the project to use the product | `base`, kept |
| Role Managed Kafka Client | For `sa-claims-worker`, `sa-adjudicator` and `sa-data-uploader` only | No other service may connect | `base`, kept |
| Network | The project's `default` network, subnet in `us-central1` | The cluster gets private addresses there | Google, with the project |
| Cluster `claims-kafka` | 3 vCPU, 3 GiB | The smallest size offered | `demo`, deleted after use |
| Four topics | 3 partitions, 3 copies, 7 days | As above | `demo`, go with the cluster |

Two locks protect the cluster: the **network** (no public address) and the **identity** (a Google role, no password). So your own
computer cannot send or read events, even when you are the owner. That is intended.

The code is [`infra/terraform/demo/kafka.tf`](../../infra/terraform/demo/kafka.tf):

| In the code | Meaning |
| --- | --- |
| `count = var.kafka ? 1 : 0` | The switch: `-var=kafka=false` leaves Kafka out |
| `capacity_config` | The size, and so the price |
| `network_configs` | The network from which it can be reached |
| `for_each` | One topic per name in the list |
| `deletion_policy = "ABANDON"` | Do not delete topics one by one; they go with the cluster |

## Before you start

1. The [account setup](01-account-and-cli-setup.md) is finished: organization, billing, budget alert, APIs and
   [Kafka limit](01-account-and-cli-setup.md#18-check-that-kafka-is-allowed-on-your-trial).
2. Terraform is [connected to the project](../../infra/terraform/README.md#once-connect-terraform-to-your-project), and `base` is applied.
3. You have time to delete it today.

Run everything from the repository root. The commands are for PowerShell; in Git Bash write `PROJECT_ID=$(gcloud config
get-value project)`.

```powershell
$PROJECT_ID = gcloud config get-value project
$PROJECT_ID    # must be the project for the demo
```

## Create with Terraform

This is the normal way. It creates Kafka together with the databases, secrets and document bucket.

**1. Look at the changes.** Nothing is created yet. On an empty project all lines say *will be created*, and none *destroyed*.

```powershell
terraform "-chdir=infra/terraform/demo" plan
```

**2. Create.** Read the list again, then type `yes`. Kafka takes 20 to 30 minutes (29 on 2026-12-22), the databases
about 8 at the same time. The cost starts now.

```powershell
terraform "-chdir=infra/terraform/demo" apply
```

**3. Wait.** Leave the terminal open and the computer awake. In another terminal:

```powershell
gcloud managed-kafka clusters describe claims-kafka --location=us-central1 --format="value(state)"
```

`CREATING` becomes `ACTIVE`. The topics follow within a short time.

**If it stops with an error,** run the same `apply` again; it continues. If you give up, still run
[delete](#delete-everything): a half-created cluster can cost money too.

## Check it

In a terminal (these commands only read):

```powershell
python infra/status.py
gcloud managed-kafka clusters describe claims-kafka --location=us-central1
gcloud managed-kafka topics list claims-kafka --location=us-central1
gcloud managed-kafka consumer-groups list claims-kafka --location=us-central1
terraform "-chdir=infra/terraform/demo" output kafka_bootstrap
terraform "-chdir=infra/terraform/demo" plan
```

| Check | Expected |
| --- | --- |
| State | `ACTIVE` |
| Size | 3 vCPU, `3221225472` bytes (3 GiB) |
| Topics | The seven above, 3 partitions and 3 copies each. Google adds internal ones whose names start with `__`; leave them alone. |
| Consumer groups | Google's own, `__internal_...`, and those of our workers once they run |
| `kafka_bootstrap` | The same as `bootstrapAddress` of the cluster; it ends in `:9092` |
| `plan` | `No changes.` |

In the console, open [Managed Kafka clusters](https://console.cloud.google.com/managedkafka/clusters), choose the project and then
`claims-kafka`. Do not change anything there: Terraform would undo it, or fail.

## Connect a service

Terraform sets this up for claims-worker and adjudicator (`workers.tf`), and for data-uploader (`machine.tf`). A service needs four things:

1. A place in the VPC: `vpc_access` with the network `default` and `PRIVATE_RANGES_ONLY`; for a virtual machine, a subnet of the same network.
2. Its own identity with the role Managed Kafka Client.
3. `KAFKA_BOOTSTRAP`: the value of the output above. It is new information after each creation, so never write it into code.
4. `KAFKA_AUTH=google`. eventkit then gets short-lived Google tokens by itself. There is no password.

How each service reaches Kafka: [networking 9.3](../shared/06-networking.md#93-on-google-cloud).

## Watch it while it runs

| Question | Where |
| --- | --- |
| Do readers keep up? | Console → cluster → **Consumer groups** → lag. It should return to 0. |
| Did an event fail? | The page *Failed events*, as admin, or `python -m eventkit.failures list` ([failure handling](../shared/04-failure-handling.md#84-replay-and-discard)) |
| Can it handle more? | First more adjudicator instances, at most 3; then more partitions and vCPU |
| What does it cost? | `python infra/status.py` now; Billing → Reports about a day later |

## Delete everything

> **Everything in Kafka, both databases and the document bucket is lost and cannot be brought back.** Note what you need first.

**1. Look at what will be deleted.**

```powershell
terraform "-chdir=infra/terraform/demo" plan -destroy
```

**2. Delete.** Type `yes`. It takes about 8 minutes, nearly all of it for Kafka.

```powershell
terraform "-chdir=infra/terraform/demo" destroy
```

**3. Prove it.** Ask Google, not Terraform:

```powershell
python infra/status.py                                          # Nothing is running.
gcloud managed-kafka clusters list --location=us-central1       # Listed 0 items.
```

If something is left, run `destroy` again. What stays is free or nearly free: `base` and the bucket with Terraform's state.

**Only Kafka, and keep the databases?** This deletes the cluster and its events, and stops most of the cost:

```powershell
terraform "-chdir=infra/terraform/demo" apply "-var=kafka=false"
```

| Level | Command | What is gone |
| --- | --- | --- |
| Only Kafka | `apply "-var=kafka=false"` | Cluster, topics, events |
| The demo (**normal**) | `destroy` in `demo` | Also databases, secrets, documents |
| The whole project, for ever | `gcloud projects delete $PROJECT_ID` | Everything. Only when the learning project is finished. |

## Create and delete by hand

This shows what Terraform does for you. It is for learning only, and costs the same.

> **Never mix the two ways.** Do this only when `python infra/status.py` says `Nothing is running.`, use the other name below, and
> delete it by hand at the end. Terraform does not know this cluster and will not delete it. `status` does show it.

```powershell
# Create: 20 to 30 minutes
gcloud managed-kafka clusters create learn-kafka --location=us-central1 --cpu=3 --memory=3GiB --subnets=projects/$PROJECT_ID/regions/us-central1/subnetworks/default

# One topic
gcloud managed-kafka topics create claim.submitted.v1 --cluster=learn-kafka --location=us-central1 --partitions=3 --replication-factor=3 --configs=retention.ms=604800000

# Look
gcloud managed-kafka topics describe claim.submitted.v1 --cluster=learn-kafka --location=us-central1

# Delete: the topic goes with the cluster
gcloud managed-kafka clusters delete learn-kafka --location=us-central1
python infra/status.py
```

The options were compared with the help of `gcloud` on 2026-12-22; this way has not been run in the project.

| | Terraform | By hand |
| --- | --- | --- |
| Shows changes first | Yes | No |
| Can be repeated | Yes, changes only what differs | No, fails if it exists |
| Remembers what to delete | Yes | You must |
| Good for | Every demo | Understanding the parts |

## Common problems

| What you see | What to do |
| --- | --- |
| `apply` runs for more than 45 minutes | Look at the state in the console. If `apply` ends with an error, run it again. |
| `RESOURCE_EXHAUSTED` or a quota error | Compare the limit with [setup guide 1.8](01-account-and-cli-setup.md#18-check-that-kafka-is-allowed-on-your-trial). If the trial refuses Kafka: [deployment guide 5.7](04-deployment-guide.md#57-if-managed-kafka-is-not-available). |
| `PERMISSION_DENIED ... API has not been used` | Enable the APIs again (setup guide 1.6) and wait two minutes |
| The subnet `default` is not found | A policy may have stopped the creation of the default network: setup guide 1.4 |
| `Error acquiring the state lock` | Another run is going on. Wait. [More](../../infra/terraform/README.md#when-something-goes-wrong) |
| The cluster is not in the console | Check project and account at the top of the page |
| Your computer cannot connect to the cluster | Intended: it is reachable only inside the VPC |
| A service cannot connect | Check, in this order: VPC settings, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, the role of its identity |
| The computer went off during `apply` | Run `status`, then `apply` again to continue or `destroy` to stop. With a lock error, see above. |

## Checklist for one session

- [ ] `status` says `Nothing is running.` and the project is the right one
- [ ] `plan` shows only new resources
- [ ] `apply`, then all of [Check it](#check-it)
- [ ] Demo or tests
- [ ] `destroy`, the same day
- [ ] `status` says `Nothing is running.`
- [ ] A day later: look at Billing → Reports

## Learn more

- [Managed Service for Apache Kafka](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs) and its
  [prices](https://cloud.google.com/managed-service-for-apache-kafka/pricing)
- [Apache Kafka introduction](https://kafka.apache.org/intro)
- In this project: [why Kafka](02-high-level-design.md#35-events), [event processing](../systems/integration/README.md#45-event-processing),
  [failure handling](../shared/04-failure-handling.md), [contracts](../../shared/contracts/README.md)
