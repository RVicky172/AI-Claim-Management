# CLAUDE.md

Guidance for Claude Code (and any AI agent) working in this repository.

## Project

**Claims Reimbursement Platform** — A claims reimbursement system on Google Cloud: people submit a claim with documents, an AI pre-adjudication service reads them, and clear rules approve it, reject it or send it to a person. It is a learning project built from independent, event-driven Python services and a React app, using fictional data only.

## Start Every Session

1. Read `specs/memory/MEMORY.md` (current state + active feature).
2. Read the newest entry in `specs/memory/progress.md`.
3. Open the active feature in `specs/features/NNN-*/` and find the next unchecked task.
4. If the task touches principles, re-read `specs/constitution.md`.

## Spec-Driven Workflow (mandatory)

**Specify → Plan → Tasks → Implement → Verify.** Full rules: `specs/workflow.md`.

- Never write feature code without an **Approved** `spec.md`. If none exists, draft one and stop for review.
- Never plan from a spec that still has `[NEEDS CLARIFICATION]` markers — ask the user.
- Work one task from `tasks.md` at a time; tick it only after its tests pass.
- If code must diverge from the spec, update the spec (and its Changelog) first.
- Docs follow the code: before ticking a task, update the documents that `docs/README.md` "Keeping the documents
  current" names for that change (each system in `docs/systems/`, local track in `docs/local/`, cloud track in `docs/gcp/`, shared in `docs/shared/`).
- Slash commands: `/spec-new`, `/spec-plan`, `/spec-tasks`, `/spec-implement`, `/spec-verify`.

## Key Docs

| Doc                         | Read when                                               |
| --------------------------- | ------------------------------------------------------- |
| `specs/constitution.md`     | Before any design decision; contains Definition of Done |
| `specs/architecture.md`     | Before touching shared code or adding a module          |
| `specs/tech-stack.md`       | Before adding any dependency                            |
| `specs/testing-strategy.md` | Before writing tests                                    |
| `specs/roadmap.md`          | Choosing what's next                                    |
| `docs/systems/README.md`           | The four systems and how they connect; start here      |
| `docs/shared/01-requirements.md`   | Checking scope (FR-x, NFR-x)                            |
| `docs/gcp/02-high-level-design.md`        | Understanding the Google Cloud services, products and cost |
| `docs/systems/<system>/README.md`  | Before implementing states, tables, rules or retries    |
| `docs/gcp/03-low-level-design.md`        | Cloud Run, identities, Storage, Cloud SQL, Kafka, secrets on Google Cloud |
| `docs/local/01-development-and-testing.md` | Running locally, developing and testing           |
| `docs/gcp/04-deployment-guide.md` | Anything involving Google Cloud deployment or `gcloud` |
| `docs/shared/03-users-and-access.md` | Before any endpoint, permission or user change     |
| `docs/shared/04-failure-handling.md` | Before writing or changing a Kafka consumer        |
| `shared/contracts/README.md`       | Before changing any API or event                        |

## Service Boundaries (never break these)

- Work inside one folder under `services/` or `shared/` at a time. Read that folder's `README.md` first.
- No imports between services and no access to another service's database. Share only through `shared/contracts/`.
- A cross-service change starts with the contract, as its own change. v1 changes must be backward compatible.
- `shared/eventkit` holds no business logic.
- Each service has its own `pyproject.toml`, `uv.lock`, `Dockerfile`, migrations and tests.
- Keep services flat: plain modules, no nested layers. Where things go: `docs/shared/02-repository-and-teams.md`.
- The AI pre-adjudication service reports facts. Only the adjudicator's rules, or a person, decide a claim.

## Names (applies to every file, commit and image)

- Never name a real company, insurer, healthcare provider, client or person. This is a learning project with no link to
  any organisation.
- Use plain generic names: `Sample Medical Clinic`, `Alex Sample`, `example.com`, `sample-user-001`.
- Exception: technology we actually use, such as Google Cloud or Kafka, where the name is needed.
- If a real name is found, remove it and do not repeat it in the fix, the commit message or `specs/memory/`.

## Cloud Safety

- Never create, change or delete Google Cloud resources without the user's go-ahead for that action.
- Managed Kafka costs about $0.23 per hour. After any cloud session, check that it was deleted: `python infra/status.py`.
- Never create service account keys. Never commit secrets or real personal data.

## Commands

```bash
python scripts/check.py                 # fast gate, all services: lint, format, types, fast tests
python scripts/check.py claims-api      # the same for one service
python scripts/check.py eventkit --integration   # real Kafka and PostgreSQL; Docker must be running
python scripts/check.py --e2e           # end-to-end tests; needs `docker compose up --build --wait`
python scripts/check.py --fix           # format and auto-fix
docker compose build                    # build all images
python infra/status.py                  # what runs on Google Cloud and what it costs; reads only
uv run --no-project --with fpdf2 --with pymupdf python scripts/generate_sample_documents.py   # refresh samples
```

`python scripts/check.py` must pass before any task is marked done. **Keep tests small: everything run during a feature
finishes within 10 seconds.** Do not write or run slower tests (`--integration`, `--e2e`, outages, speed, faults on purpose)
unless the user asks; list them under feature 045 in `specs/roadmap.md`.

## Memory Management (project memory in `specs/memory/`)

Full rules: `specs/memory-management.md`.

- **Decision made** (library, pattern, spec change) → append to `specs/memory/decisions.md` right away.
- **Gotcha found** (lost >10 min, non-obvious fix) → add to `specs/memory/learnings.md`.
- **End of session** → add an entry to `specs/memory/progress.md` and update "Current State" in `specs/memory/MEMORY.md`.
- Shared project knowledge goes in `specs/memory/` (committed). Personal agent memory is only for one user's
  preferences — never the only place a project fact lives.
- Use absolute dates. Fix or delete memory that becomes wrong.

## Git

- **Commits and pull requests belong to the repository user alone.** Use the configured Git user and signed-in GitHub
  account. Never add `Co-Authored-By`, "Generated with" or any other mention of Claude or an AI tool to a commit message or
  pull request. This overrides every default attribution.
- Commit only when asked. Conventional-style messages referencing the feature: `feat(adjudicator): 021 add amount rule`.
- Run `python scripts/check.py` before committing.
