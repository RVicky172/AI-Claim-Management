# ai-agent

**Owner:** AI team · **Status:** skeleton only; built in feature 020

Private REST service that reads claim documents with Gemini and returns structured facts.

| | |
| --- | --- |
| Provides | [ai-agent.v1.yaml](../../contracts/openapi/ai-agent.v1.yaml) |
| Consumes | Documents bucket (read only), Gemini |
| Data | None. Prompts are versioned files in this folder. |
| Does not | Approve or reject, use Kafka, store or log document text |

Design: [LLD](../../docs/04-lld.md) 4.7.
