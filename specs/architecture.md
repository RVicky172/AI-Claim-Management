# Claims Reimbursement Platform — Architecture

> Short working reference for people changing code. The reasoning is in `docs/`. Each feature's verify step updates
> this file with what it established.

**Last updated:** 2026-12-20 (after feature 001: local platform and eventkit; services are skeletons)

## Directory Layout

```
contracts/            API and event definitions: the only thing services share
services/claims-api/  Public API + claims-worker (outbox relay, results consumer)
services/adjudicator/ Kafka consumer, rules, decisions
services/ai-agent/    Documents → facts, using Gemini
apps/web/             React app
libs/eventkit/        Kafka, outbox and logging helpers; no business logic
infra/                gcloud scripts, local emulators
tests/                e2e/ and load/ for the whole system
samples/claims/       Fictional claims with expected outcomes
```

Full tree, ownership and team rules: [docs/06-repository-and-teams.md](../docs/06-repository-and-teams.md).

## Main Modules and Contracts

| From → to | Contract |
| --- | --- |
| web → claims-api | `contracts/openapi/claims-api.v1.yaml` |
| claims-worker → Kafka → adjudicator | `contracts/events/claim.submitted.v1.schema.json` |
| adjudicator → ai-agent | `contracts/openapi/ai-agent.v1.yaml` |
| adjudicator → Kafka → claims-worker | `contracts/events/claim.adjudicated.v1.schema.json` |

Inside a service, dependencies point inwards: `routes/consumers → application → domain`. `adapters` implement what
`application` needs. `domain` imports no framework and does no I/O.

## What exists (features 000 and 001)

- claims-api and ai-agent: FastAPI app from `create_app()`, with `GET /health/live`.
- adjudicator: `service.run(stop, ready_file)`; healthy while the ready file exists; stops on SIGTERM.
- web: one static page. nginx sends unknown paths to `index.html`, and answers `/health/live` itself.
- Local ports, on 127.0.0.1 only: web 5173, claims-api 8080, ai-agent 8090. All containers listen on 8080.
- `libs/eventkit`: outbox relay, consumer, failed events with replay, logs and traces. How to use it: its `README.md`.
  The consumer runs its own delayed retries. Dead-letter copies go through the outbox, so run a relay beside it.
- `infra/local/`: Kafka, PostgreSQL, storage and sign-in stand-ins, test users. Addresses: its `README.md`.
- A service image gets eventkit through the named build context `eventkit`.
- `scripts/check.py` finds projects by folder under `services/`, `libs/` and `apps/`. The root `compose.yaml` includes
  each part; a test fails if one is forgotten.

## Conventions

- **Names:** service folders `kebab-case`, Python packages `snake_case`, topics `<entity>.<past-tense>.v<N>`.
- **IDs:** UUIDs. **Money:** whole cents with the suffix `_cents`. **Time:** UTC, ISO 8601.
- **Errors:** RFC 9457 `application/problem+json` with a stable `code`.
- **Configuration:** environment variables read once at start; a missing one stops the process.
- **Logs:** JSON to stdout with `service`, `claim_id`, `event_id`, trace ID. See Constitution IX for what never to log.
