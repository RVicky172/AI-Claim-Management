# adjudicator

**Owner:** Adjudication team · **Status:** skeleton with eventkit logs; built in feature 021

Kafka consumer that decides claims. It applies rules to the claim and to the facts returned by the AI agent.

| | |
| --- | --- |
| Provides | [claim.adjudicated.v1](../../shared/contracts/events/claim.adjudicated.v1.schema.json) |
| Consumes | [claim.submitted.v1](../../shared/contracts/events/claim.submitted.v1.schema.json), consumer group `adjudicator`; [ai-agent.v1.yaml](../../shared/contracts/openapi/ai-agent.v1.yaml) |
| Data | `adjudication` database |
| Does not | Read documents, call Gemini, write to the claims database |

Design: [LLD](../../docs/04-lld.md) 4.5 and 4.6. Expected outcomes: [samples](../../tests/samples/README.md).

## Rules

- Package `adjudicator`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Rules are pure functions in the documented order. Test both sides of every limit.
- Commit the Kafka offset only after the result is stored. Every event may arrive twice.
- The process has no HTTP port. It is healthy while the file in `READY_FILE` exists, and must stop within 10 seconds.
- Check: `python scripts/check.py adjudicator` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
