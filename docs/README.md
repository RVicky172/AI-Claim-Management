# Documentation

The documents fall into three groups. Read **System** first, then the track you need: **Local** to run, change and
test the platform on your own machine (free, no Google account), or **Google Cloud** to deploy and run it there.

## System: what it does, for both tracks

| Document | Answers |
| --- | --- |
| [System documentation index](system/README.md) | Shared requirements, ownership, access, failure handling and detailed design in reading order |
| [01 Requirements](system/01-requirements.md) | What must the system do, and what is out of scope? |
| [02 Repository structure and team ownership](system/02-repository-and-teams.md) | Where does code live, and how do teams work independently? |
| [03 Users, roles and groups](system/03-users-and-access.md) | Who may do what, and how is it checked? |
| [04 Failure handling](system/04-failure-handling.md) | What happens when something breaks, and how do we replay it? |
| [05 Detailed design](system/05-detailed-design.md) | API, upload, states, tables, events, rules, AI pre-adjudication, human review |
| [06 Glossary](system/06-glossary.md) | What does a project term mean? |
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
| [Google Cloud documentation index](gcp/README.md) | What is planned, and where should I start? |
| [01 Account and CLI setup](gcp/01-account-and-cli-setup.md) | How do I get an account, control cost and run `gcloud`? |
| [02 High-level design](gcp/02-high-level-design.md) | Which GCP products, how data flows, security, scaling and cost |
| [03 Low-level design](gcp/03-low-level-design.md) | Cloud Run, identities, observability, Storage, Cloud SQL, Kafka, secrets, Gemini |
| [04 Deployment guide](gcp/04-deployment-guide.md) | How is cloud deployment, demo and teardown intended to work? |

## Per service

Each service's README is the canonical record of its responsibility, settings, modules and check command. **claims-worker**
runs from the claims-api image and is documented in the claims-api README.

| Service | Documentation |
| --- | --- |
| web | [services/web](../services/web/README.md) |
| claims-api and claims-worker | [services/claims-api](../services/claims-api/README.md) |
| adjudicator | [services/adjudicator](../services/adjudicator/README.md) |
| ai-pre-adjudication | [services/ai-pre-adjudication](../services/ai-pre-adjudication/README.md) |
| Shared Kafka runtime | [shared/eventkit](../shared/eventkit/README.md) |

## Source of truth

When a summary and a detailed document differ, use the canonical source below and update summaries to link back to it.

| Topic | Canonical source | Authority |
| --- | --- | --- |
| System requirements, access and failure policies | [System documentation](system/README.md) | Applies to both local and cloud environments |
| Exact API and event definitions | [Shared contracts](../shared/contracts/README.md) | OpenAPI and JSON Schema files under `shared/contracts/` |
| Service behavior, settings, modules and check commands | The service README listed above | `claims-worker` is part of claims-api |
| Local runtime topology, ports and active configuration | [Compose configuration](../compose.yaml) | The file defines what starts and how containers are configured |
| Local setup, development and testing workflow | [Local documentation](local/README.md) | The local path does not require Google Cloud |
| Google Cloud architecture and deployment target | [Google Cloud documentation](gcp/README.md) | Describes the target; it is not evidence of a deployed system |

## Keeping the documents current

When a change alters any of these, update the document in the same change:

| You changed | Update |
| --- | --- |
| A service setting, module or start command | That service's README; the local guide if its workflow changes |
| A local container, port or stand-in | `compose.yaml` and [local platform](../infra/local/README.md) (the one address list; a test checks ports), and the local guide if its workflow changes |
| A feature is finished | The Feature and Status columns in [requirements](system/01-requirements.md) 2.3 and 2.4 |
| A shared requirement, role or failure policy | The corresponding document in [system docs](system/README.md) |
| A table, state, rule, retry or event flow | [Detailed design](system/05-detailed-design.md) and its diagram source |
| A GCP product, identity, Cloud Run setting or price | [GCP LLD](gcp/03-low-level-design.md) first, then the service's "On Google Cloud" section, [GCP HLD](gcp/02-high-level-design.md) and [deployment guide](gcp/04-deployment-guide.md) |
| A project term | [Glossary](system/06-glossary.md) |
| An API or event | `shared/contracts/` first, then the producer/consumer service READMEs and [detailed design](system/05-detailed-design.md) |

GCP diagrams and their sources are in [gcp/diagrams/](gcp/diagrams/README.md). Work is tracked in
[specs/roadmap.md](../specs/roadmap.md).
