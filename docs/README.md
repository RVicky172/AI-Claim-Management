# Documentation

The platform is four separate systems: **Claims**, **Integration**, **AI pre-adjudication** and **Adjudication**.
Start with the systems, then read the shared documents, then the track you need: **Local** to run, change and test the
platform on your own machine (free, no Google account), or **Google Cloud** to deploy and run it there.

## The four systems

| System | Answers |
| --- | --- |
| [Overview and connections](systems/README.md) | Which systems exist, and which events and APIs connect them? |
| [Claims](systems/claims/README.md) | How do people submit claims and documents, and see outcomes? |
| [Integration](systems/integration/README.md) | How do events travel, and what happens when one fails? |
| [AI pre-adjudication](systems/ai-pre-adjudication/README.md) | How are documents read, and what facts come back? |
| [Adjudication](systems/adjudication/README.md) | How is a claim decided, and how does a person's review count? |

## Shared: requirements and rules for every system

| Document | Answers |
| --- | --- |
| [Shared documentation index](shared/README.md) | Shared requirements, ownership, access, failure handling and glossary in reading order |
| [01 Requirements](shared/01-requirements.md) | What must the system do, and what is out of scope? |
| [02 Repository structure and team ownership](shared/02-repository-and-teams.md) | Where does code live, and how do teams work independently? |
| [03 Users, roles and groups](shared/03-users-and-access.md) | Who may do what, and how is it checked? |
| [04 Failure handling](shared/04-failure-handling.md) | What happens when something breaks, and how do we replay it? |
| [05 Glossary](shared/05-glossary.md) | What does a project term mean? |
| [06 Networking](shared/06-networking.md) | How do the services and the CI/CD pipeline connect, locally and on Google Cloud? |
| [Contracts](../shared/contracts/README.md) | Exact API and event shapes |

## Local: develop and test on your machine

| Document | Answers |
| --- | --- |
| [Local documentation index](local/README.md) | In what order should I read the local guides? |
| [Local development guide](local/01-development-and-testing.md) | How do I run, change, check and debug it? |
| [Local platform](../infra/local/README.md) | Which containers stand in for Google Cloud, and what they do not copy |
| [Testing strategy](../specs/testing-strategy.md) | Which tests exist, and when to run the slow ones |
| [Sample claims](../tests/samples/README.md) | Fictional claims and their expected outcomes |

## Google Cloud: deploy and operate

| Document | Answers |
| --- | --- |
| [Google Cloud documentation index](gcp/README.md) | What runs on Google Cloud, and where should I start? |
| [01 Account and CLI setup](gcp/01-account-and-cli-setup.md) | How do I get an account, control cost and run `gcloud`? |
| [02 High-level design](gcp/02-high-level-design.md) | Which GCP products, how data flows, security, scaling and cost |
| [03 Low-level design](gcp/03-low-level-design.md) | Cloud Run, identities, observability, Storage, Cloud SQL, Kafka, secrets, Gemini |
| [04 Deployment guide](gcp/04-deployment-guide.md) | How is cloud deployment, demo and teardown intended to work? |
| [05 Kafka guide](gcp/05-kafka-guide.md) | What is Kafka, and how do I create, check and delete it on Google Cloud? |
| [06 Terraform guide](gcp/06-terraform-guide.md) | Why Terraform, what does our code do, and which commands are there? |
| [07 Services and workflows](gcp/07-services-and-workflows.md) | Which Google Cloud services do we use, and what happens in each? |
| [08 Demo guide](gcp/08-demo-guide.md) | How do I run a complete demo: up, check, show, down? |

## Per service

Each service's README is the canonical record of its responsibility, settings, modules and check command. **claims-worker**
runs from the claims-api image and is documented in the claims-api README.

| Service | System | Documentation |
| --- | --- | --- |
| web | Claims | [services/web](../services/web/README.md) |
| claims-api and claims-worker | Claims | [services/claims-api](../services/claims-api/README.md) |
| data-uploader | AI pre-adjudication | [services/data-uploader](../services/data-uploader/README.md) |
| ai-pre-adjudication | AI pre-adjudication | [services/ai-pre-adjudication](../services/ai-pre-adjudication/README.md) |
| adjudicator | Adjudication | [services/adjudicator](../services/adjudicator/README.md) |
| Shared Kafka runtime | Integration | [shared/eventkit](../shared/eventkit/README.md) |

## Source of truth

When a summary and a detailed document differ, use the canonical source below and update summaries to link back to it.

| Topic | Canonical source | Authority |
| --- | --- | --- |
| What each system does, owns and must never do; its design (states, tables, rules, events) | The [system's page](systems/README.md) | One page per system; section numbers such as 4.6 are stable |
| How the systems connect | [Connections](systems/README.md#connections) | Every topic and API, with its contract |
| Requirements, access and failure policies | [Shared documentation](shared/README.md) | Applies to every system, locally and on Google Cloud |
| Exact API and event definitions | [Shared contracts](../shared/contracts/README.md) | OpenAPI and JSON Schema files under `shared/contracts/` |
| Service behavior, settings, modules and check commands | The service README listed above | `claims-worker` is part of claims-api |
| Local runtime topology, ports and active configuration | [Compose configuration](../compose.yaml) | The file defines what starts and how containers are configured |
| Local setup, development and testing workflow | [Local documentation](local/README.md) | The local path does not require Google Cloud |
| Google Cloud architecture and deployment | [Google Cloud documentation](gcp/README.md) | Describes the platform between up and down; `python infra/status.py` says what runs now |

## Keeping the documents current

When a change alters any of these, update the document in the same change:

| You changed | Update |
| --- | --- |
| A service setting, module or start command | That service's README; the local guide if its workflow changes |
| A local container, port or stand-in | `compose.yaml` and [local platform](../infra/local/README.md) (the one address list; a test checks ports), and the local guide if its workflow changes |
| A feature is finished | The Feature and Status columns in [requirements](shared/01-requirements.md) 2.3 and 2.4 |
| A shared requirement, role or failure policy | The corresponding document in [shared docs](shared/README.md) |
| A table, state, rule, retry or event flow, or what a system owns or must never do | The Design section of the system that owns it ([four systems](systems/README.md)) and its diagram source |
| A GCP product, identity, Cloud Run setting or price | [GCP LLD](gcp/03-low-level-design.md) first, then the service's "On Google Cloud" section, [GCP HLD](gcp/02-high-level-design.md) and [deployment guide](gcp/04-deployment-guide.md) |
| An address, port, subnet or way of connecting | [Networking](shared/06-networking.md) and its diagrams |
| A project term | [Glossary](shared/05-glossary.md) |
| A new service or connection between systems | The [system's page](systems/README.md) (a test checks that every service has one), and [Connections](systems/README.md#connections) |
| An API or event | `shared/contracts/` first, then the producer/consumer service READMEs and the Design sections of their [systems](systems/README.md) |

GCP diagrams and their sources are in [gcp/diagrams/](gcp/diagrams/README.md). Work is tracked in
[specs/roadmap.md](../specs/roadmap.md).
