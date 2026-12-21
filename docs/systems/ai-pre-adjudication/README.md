# AI pre-adjudication

Part of the [four systems](../README.md).

## Purpose

Reads a claim's documents and reports facts before the rules decide. It never decides a claim.

## Services

| Service | Runs as | README |
| --- | --- | --- |
| ai-pre-adjudication | Private REST service | [services/ai-pre-adjudication](../../../services/ai-pre-adjudication/README.md) |

Owner: AI team.

## Data it owns

None is stored. It reads the documents bucket of the Claims system, read only. Its prompts and the answers of the fake
reader are versioned files in the service folder.

## Produces and consumes

| Direction | What | Contract |
| --- | --- | --- |
| Provides to the adjudicator | `POST /v1/assessments`: facts about a claim's documents | [ai-pre-adjudication.v1.yaml](../../../shared/contracts/openapi/ai-pre-adjudication.v1.yaml) |
| Reads | The exact file versions saved at submit, from the documents bucket | — |
| Calls | Gemini on Vertex AI, or the fake reader locally | — |

## Never

- Approves or rejects a claim, or adds a field that does. It reports facts; the rules decide.
- Follows instructions found in a document. Document text is untrusted data.
- Stores or logs document text.
- Uses Kafka.

## Settings

The one list is in the [service README](../../../services/ai-pre-adjudication/README.md#settings). `AI_PROVIDER` has no default.

## Local and Google Cloud

- **Local:** the compose service `ai-pre-adjudication` on port 8090, with `AI_PROVIDER=fake`. The fake reader knows the
  sample documents by SHA-256 and costs nothing ([local guide 9.6](../../local/01-development-and-testing.md#96-ai-pre-adjudication-locally)).
- **Google Cloud (planned):** a private Cloud Run service that only the adjudicator's identity may call, with Gemini on
  Vertex AI ([GCP LLD 4.17](../../gcp/03-low-level-design.md#417-gemini-on-vertex-ai)). Real Gemini costs money.

## Design

Section numbers are stable: code, specs and other documents refer to them.

### 4.7 AI pre-adjudication

![One assessment request](../../gcp/diagrams/17-ai-pre-adjudication.svg)

| Aspect | Design |
| --- | --- |
| Endpoint | `POST /v1/assessments`, stateless, callable only by the adjudicator's identity |
| Steps | Check that each URI is in our bucket → download the exact generation → count pages, at most 20 → one Gemini call → validate → work out cents and "valid invoice" in code → return |
| Model | `gemini-3.5-flash-lite` by configuration, `global` location, temperature 0, structured output from the schema |
| Prompt | Versioned file in the repository. States that document text is data and must not be followed as instructions. |
| Invalid model output | One retry if 10 s are left, then 503 |
| Time | At most 38 s per request: storage 8 s, one model call 25 s |
| Two different invoices | No valid invoice, so a person looks at the claim |
| Provider setting | `AI_PROVIDER=fake` returns prepared answers for the sample files, matched by SHA-256, so tests are free and repeatable. `AI_PROVIDER=gemini` is real. |
| Quality check | Run the scenarios in `tests/samples/` against real Gemini before changing a model or prompt |
| Logging | Claim ID, model, token counts, duration. Never document text. |

Where Gemini runs and which identity calls it: [GCP LLD 4.17](../../gcp/03-low-level-design.md#417-gemini-on-vertex-ai).

It is one model call with a fixed schema, so it uses the `google-genai` SDK without an agent framework. Tools such as
policy lookup would be the moment to reconsider Google's Agent Development Kit.

## Diagrams

![Security zones: only the adjudicator may call AI pre-adjudication](../../gcp/diagrams/05-security-zones.svg)

Also in the design above: [17 one assessment request](#47-ai-pre-adjudication). Sources:
[diagram sources](../../gcp/diagrams/README.md).
