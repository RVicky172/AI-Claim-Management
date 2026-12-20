# claims-api

**Owner:** Claims team · **Status:** skeleton only; built in features 010 to 013, 022

Public REST API for claims, plus the **claims-worker**, which runs from the same image: it publishes
`claim.submitted.v1` and saves the outcome from `claim.adjudicated.v1`.

| | |
| --- | --- |
| Provides | [claims-api.v1.yaml](../../shared/contracts/openapi/claims-api.v1.yaml), [claim.submitted.v1](../../shared/contracts/events/claim.submitted.v1.schema.json) |
| Consumes | [claim.adjudicated.v1](../../shared/contracts/events/claim.adjudicated.v1.schema.json), consumer group `claims-results` |
| Data | `claims` database, documents bucket |
| Does not | Decide claims, call the AI agent, handle file bytes from users |

Design: [LLD](../../docs/04-lld.md) 4.1 to 4.5. Folder layout: [repository guide](../../docs/06-repository-and-teams.md).

## Rules

- Package `claims_api`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Plain modules, listed in the [repository guide](../../docs/06-repository-and-teams.md#62-inside-a-service). `rules.py` does no I/O.
- Every endpoint must exist in `shared/contracts/openapi/claims-api.v1.yaml` with the same `operationId`; a test checks it.
- Never accept file bytes. Never put a file name in an object path. Never log tokens or signed URLs.
- Check: `python scripts/check.py claims-api` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
