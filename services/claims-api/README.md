# claims-api

**Owner:** Claims team · **Status:** skeleton only; built in features 010 to 013, 022

Public REST API for claims, plus the **claims-worker**, which runs from the same image: it publishes
`claim.submitted.v1` and saves the outcome from `claim.adjudicated.v1`.

| | |
| --- | --- |
| Provides | [claims-api.v1.yaml](../../contracts/openapi/claims-api.v1.yaml), [claim.submitted.v1](../../contracts/events/claim.submitted.v1.schema.json) |
| Consumes | [claim.adjudicated.v1](../../contracts/events/claim.adjudicated.v1.schema.json), consumer group `claims-results` |
| Data | `claims` database, documents bucket |
| Does not | Decide claims, call the AI agent, handle file bytes from users |

Design: [LLD](../../docs/04-lld.md) 4.1 to 4.5. Folder layout: [repository guide](../../docs/06-repository-and-teams.md).
