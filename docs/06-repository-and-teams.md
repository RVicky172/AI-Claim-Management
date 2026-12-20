# 6. Repository structure and team ownership

One repository, independent services. Each service folder is complete in itself: a team can open only that folder,
build it, test it, deploy it and, later, move it to its own repository.

## 6.1 Target layout

```
claims-data-uploader/
├── contracts/                  Shared API and event definitions. The only meeting point.
│   ├── openapi/
│   └── events/                 JSON Schemas + examples
├── services/
│   ├── claims-api/             Claims team
│   │   ├── src/claims_api/
│   │   │   ├── api/            Routes, request models, authentication
│   │   │   ├── application/    Use cases: create, submit, apply outcome
│   │   │   ├── domain/         Claim states and rules. No I/O.
│   │   │   ├── adapters/       SQL, Cloud Storage, Firebase
│   │   │   ├── main.py         API entry point
│   │   │   └── worker.py       Outbox relay + results consumer entry point
│   │   ├── migrations/         Alembic, for this service's database only
│   │   ├── tests/              unit/ contract/ integration/
│   │   ├── pyproject.toml      Own dependencies
│   │   ├── uv.lock             Own versions
│   │   ├── Dockerfile
│   │   ├── compose.yaml        This service + only what it needs
│   │   ├── CLAUDE.md           Service-specific rules for AI agents
│   │   └── README.md           Purpose, owner, how to run
│   ├── adjudicator/            Adjudication team. Same shape.
│   └── ai-agent/               AI team. Same shape, plus prompts/ and evals/, no migrations.
├── apps/
│   └── web/                    Web team. React, TypeScript, Vite. src/features/{auth,claims,reviews}
├── libs/
│   └── eventkit/               Small Python library: Kafka sign-in, consumer loop, outbox, JSON logs
├── infra/                      Platform team
│   ├── gcloud/                 Cloud scripts
│   └── local/                  Emulator images and setup
├── tests/
│   ├── e2e/                    Whole system, through public interfaces only
│   └── load/                   k6
├── samples/claims/             Fictional documents with expected outcomes
├── scripts/                    check.py, document generator
├── docs/  specs/  memory/      Design, feature specs, project memory
├── .github/workflows/          One per service + reusable ones
└── compose.yaml                Includes every service's compose.yaml
```

`src/` inside a service keeps tests honest: they import the installed package, as production does.

## 6.2 Who owns what

| Team | Owns | Depends on |
| --- | --- | --- |
| Claims | `services/claims-api`, `claims` database, `claims-api.v1`, `claim.submitted.v1` | `claim.adjudicated.v1` |
| Adjudication | `services/adjudicator`, `adjudication` database, `claim.adjudicated.v1` | `claim.submitted.v1`, `ai-agent.v1` |
| AI | `services/ai-agent`, prompts, evaluations, `ai-agent.v1` | Document bucket (read) |
| Web | `apps/web` | `claims-api.v1` |
| Platform | `infra`, `libs/eventkit`, `.github`, root `compose.yaml` | – |

One person can hold every role. The boundaries still help, because each change stays small.

## 6.3 Rules that keep teams independent

1. **No imports between services.** Not even for a constant.
2. **No reading another service's database.** Use its API or events.
3. **Contract first.** A feature that crosses services starts with a pull request to `contracts/`. Then all teams work
   at the same time against it. See [the rules](../contracts/README.md).
4. **Own lockfile per service.** One team can upgrade a library without asking the others.
5. **`eventkit` stays small and has no business logic.** It may know Kafka and the outbox, never "claim". A change
   runs the tests of every service that uses it. If it starts slowing teams down, copy it into the services.
6. **Deploy alone.** If two services must be released together, the contract change was not compatible.

Rules 1 and 2 are enforced, not just written: an import check in each service's gate, and separate database users.

## 6.4 Working without the other teams

| Team | Uses instead of the real thing |
| --- | --- |
| Web | A mock server generated from `claims-api.v1.yaml` |
| Claims | Publishes the example `claim.adjudicated.v1` message to local Kafka |
| Adjudication | Publishes the example `claim.submitted.v1` message; a stub of `ai-agent.v1` |
| AI | Calls its own endpoint with files from `samples/claims/`; no Kafka or database |

```powershell
cd services/adjudicator
docker compose up --build     # adjudicator, its database, Kafka, agent stub. Nothing else.
```

## 6.5 Branches and reviews

- `main` is always deployable. Work in short branches named `<service>/<feature-number>-<name>`, for example
  `adjudicator/021-rules`. The current redesign branch, `feature/claims-reimbursement-gcp-redesign`, merges after
  Phase 0.
- Keep a pull request inside one service folder. Contract changes go in their own.
- Commit style: `feat(adjudicator): 021 add amount rule`.
- A `CODEOWNERS` file maps folders to reviewers. On a private repository GitHub enforces it only on paid plans, so
  until then the ownership table above is the agreement.

## 6.6 When to split into separate repositories

Stay together while contracts change often and teams are small. Move a service out when its team needs different access
rights or a different release process. Because it has its own dependencies, tests, image and contracts, only the
contract files need to be published as a package.
