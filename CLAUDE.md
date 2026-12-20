# CLAUDE.md

Guidance for Claude Code (and any AI agent) working in this repository.

## Project

**Claims Reimbursement Platform** — A claims reimbursement system on Google Cloud: people submit a claim with documents, an AI agent reads them, and clear rules approve it, reject it or send it to a person. It is a learning project built from independent, event-driven Python services and a React app, using fictional data only.

## Start Every Session

1. Read `memory/MEMORY.md` (current state + active feature).
2. Read the newest entry in `memory/progress.md`.
3. Open the active feature in `specs/features/NNN-*/` and find the next unchecked task.
4. If the task touches principles, re-read `specs/constitution.md`.

## Spec-Driven Workflow (mandatory)

**Specify → Plan → Tasks → Implement → Verify.** Full rules: `specs/workflow.md`.

- Never write feature code without an **Approved** `spec.md`. If none exists, draft one and stop for review.
- Never plan from a spec that still has `[NEEDS CLARIFICATION]` markers — ask the user.
- Work one task from `tasks.md` at a time; tick it only after its tests pass.
- If code must diverge from the spec, update the spec (and its Changelog) first.
- Slash commands: `/spec-new`, `/spec-plan`, `/spec-tasks`, `/spec-implement`, `/spec-verify`.

## Key Docs

| Doc                         | Read when                                               |
| --------------------------- | ------------------------------------------------------- |
| `specs/constitution.md`     | Before any design decision; contains Definition of Done |
| `specs/architecture.md`     | Before touching shared code or adding a module          |
| `specs/tech-stack.md`       | Before adding any dependency                            |
| `specs/testing-strategy.md` | Before writing tests                                    |
| `specs/roadmap.md`          | Choosing what's next                                    |
| `docs/02-requirements.md`   | Checking scope (FR-x, NFR-x)                            |
| `docs/03-hld.md`            | Understanding services, GCP products and cost           |
| `docs/04-lld.md`            | Before implementing states, tables, rules or retries    |
| `docs/05-deployment-guide.md` | Running locally or anything involving `gcloud`        |
| `docs/07-users-and-access.md` | Before any endpoint, permission or user change     |
| `docs/08-failure-handling.md` | Before writing or changing a Kafka consumer        |
| `contracts/README.md`       | Before changing any API or event                        |

## Service Boundaries (never break these)

- Work inside one folder under `services/`, `apps/` or `libs/` at a time. Read that folder's `README.md` first.
- No imports between services and no access to another service's database. Share only through `contracts/`.
- A cross-service change starts with the contract, as its own change. v1 changes must be backward compatible.
- `libs/eventkit` holds no business logic.
- Each service has its own `pyproject.toml`, `uv.lock`, `Dockerfile`, migrations and tests.
- The AI agent reports facts. Only the adjudicator's rules, or a person, decide a claim.

## Names (applies to every file, commit and image)

- Never name a real company, insurer, healthcare provider, client or person. This is a learning project with no link to
  any organisation.
- Use plain generic names: `Sample Medical Clinic`, `Alex Sample`, `example.com`, `sample-user-001`.
- Exception: technology we actually use, such as Google Cloud or Kafka, where the name is needed.
- If a real name is found, remove it and do not repeat it in the fix, the commit message or `memory/`.

## Cloud Safety

- Never create, change or delete Google Cloud resources without the user's go-ahead for that action.
- Managed Kafka costs about $0.23 per hour. After any cloud session, check that it was deleted.
- Never create service account keys. Never commit secrets or real personal data.

## Commands

```bash
python scripts/check.py                 # fast gate, all services: lint, format, types, unit and contract tests
python scripts/check.py claims-api      # the same for one service
python scripts/check.py --unit          # unit tests only
python scripts/check.py eventkit --integration   # real Kafka and PostgreSQL; Docker must be running
python scripts/check.py --e2e           # end-to-end tests; needs `docker compose up --build --wait`
python scripts/check.py --fix           # format and auto-fix
docker compose build                    # build all images
uv run --no-project --with fpdf2 --with pymupdf python scripts/generate_sample_documents.py   # refresh samples
```

`python scripts/check.py` must pass before any task is marked done.

## Memory Management (project memory in `memory/`)

Full rules: `specs/memory-management.md`.

- **Decision made** (library, pattern, spec change) → append to `memory/decisions.md` right away.
- **Gotcha found** (lost >10 min, non-obvious fix) → add to `memory/learnings.md`.
- **End of session** → add an entry to `memory/progress.md` and update "Current State" in `memory/MEMORY.md`.
- Shared project knowledge goes in `memory/` (committed). Personal agent memory is only for one user's
  preferences — never the only place a project fact lives.
- Use absolute dates. Fix or delete memory that becomes wrong.

## Git

- Commit only when asked. Conventional-style messages referencing the feature: `feat(adjudicator): 021 add amount rule`.
- Run `python scripts/check.py` before committing.
