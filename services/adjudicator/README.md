# adjudicator

**Owner:** Adjudication team · **Status:** skeleton with eventkit logs; built in feature 021

Kafka consumer that decides claims. It applies rules to the claim and to the facts returned by the AI agent.

| | |
| --- | --- |
| Provides | [claim.adjudicated.v1](../../contracts/events/claim.adjudicated.v1.schema.json) |
| Consumes | [claim.submitted.v1](../../contracts/events/claim.submitted.v1.schema.json), consumer group `adjudicator`; [ai-agent.v1.yaml](../../contracts/openapi/ai-agent.v1.yaml) |
| Data | `adjudication` database |
| Does not | Read documents, call Gemini, write to the claims database |

Design: [LLD](../../docs/04-lld.md) 4.5 and 4.6. Expected outcomes: [samples](../../samples/README.md).
