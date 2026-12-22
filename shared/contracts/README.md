# Contracts

The only things services may share. Everything else inside a service is private to its team.

| File | Producer / owner | Consumers |
| --- | --- | --- |
| [openapi/claims-api.v1.yaml](openapi/claims-api.v1.yaml) | claims-api | web |
| [openapi/ai-pre-adjudication.v1.yaml](openapi/ai-pre-adjudication.v1.yaml) | ai-pre-adjudication | data-uploader |
| [events/claim.submitted.v1.schema.json](events/claim.submitted.v1.schema.json) | claims-api | adjudicator, data-uploader |
| [events/claim.pre-adjudicated.v1.schema.json](events/claim.pre-adjudicated.v1.schema.json) | data-uploader | adjudicator |
| [events/claim.adjudicated.v1.schema.json](events/claim.adjudicated.v1.schema.json) | adjudicator | claims-api (results worker) |
| [events/claim.reviewed.v1.schema.json](events/claim.reviewed.v1.schema.json) | claims-api | adjudicator (AI feedback) |
| [events/failed-event.changed.v1.schema.json](events/failed-event.changed.v1.schema.json) | every service with a consumer (eventkit) | claims-api (admin page) |
| [events/failed-event.action-requested.v1.schema.json](events/failed-event.action-requested.v1.schema.json) | claims-api | claims-api, adjudicator, data-uploader (eventkit) |
| [events/claims.dead-letter.v1.schema.json](events/claims.dead-letter.v1.schema.json) | any consumer | People, alerts |

## Rules

1. **Change the contract first**, in its own pull request, reviewed by the owner and every consumer in the table.
2. **Compatible change** (new optional field): edit the v1 file. Consumers ignore unknown fields.
3. **Breaking change** (remove, rename, retype, new required field, new enum value): add a v2 file and topic or
   path. The producer publishes both until every consumer has moved, then v1 is removed.
4. Each service writes its own models. Its contract tests check them against these files and the
   [examples](events/examples/), so drift fails the build of the service that drifted.
