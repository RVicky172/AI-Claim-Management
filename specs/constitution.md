# Claims Reimbursement Platform — Constitution

> The non-negotiable principles of this project. Every spec, plan, task, and line of code must comply.
> If a change needs to break a principle, amend this document first (see "Governance & Amendments").

**Version:** 1.3.1 · **Ratified:** 2026-12-20 · **Amended:** 2026-12-21 (1.3.1: the AI service is called AI pre-adjudication, D-036)

---

## Mission

A claims reimbursement system on Google Cloud: people submit a claim with documents, an AI pre-adjudication service reads them, and clear rules approve it, reject it or send it to a person. It is a learning project built from independent, event-driven Python services and a React app, using fictional data only.

## Core Principles

### I. Spec Before Code

No feature code is written without an approved spec in `specs/features/NNN-name/`.
The flow is always **Specify → Plan → Tasks → Implement → Verify** (see `workflow.md`).
Bug fixes and refactors that do not change behavior may skip the spec but must still be logged in `specs/memory/progress.md`.

### II. Test-Gated Delivery

- No task is "done" until its tests pass: `python scripts/check.py` (under 10 seconds). Slow tests wait for feature 045.
- Pure logic is unit-tested, test-first: write the failing test, then the code.
- Tests wait on real signals, never fixed sleeps; anything time-dependent takes time as an input so tests are
  deterministic.

### III. Simplicity and Small Dependencies

- Prefer the platform and small in-house helpers over new libraries.
- Adding a runtime dependency requires a justification in `specs/tech-stack.md` (size, license, why not
  hand-rolled) and a `specs/memory/decisions.md` entry.
- YAGNI: build what the current roadmap phase needs, nothing more.

### IV. Memory Is Maintained

- Agents and humans keep `specs/memory/` current: decisions, progress, and learnings (see `memory-management.md`).
- A session that changes direction or discovers a pitfall records it before ending.

### V. Services Are Independent

- A service never imports another service's code or reads its database.
- Services meet only in `shared/contracts/`. The contract changes first; v1 changes stay backward compatible.
- Every backend service can be built, tested, deployed and rolled back alone.

### VI. Events Are Never Lost and Safe to Repeat

- An event is written to the outbox in the same transaction as the data it describes.
- Every consumer handles the same event twice without a second effect, and a test proves it.
- The Kafka offset is committed only after the result, or the failure, is stored.
- One failing event never blocks others, and can be replayed. A dependency that is down pauses work; nothing is skipped.

### VII. AI Reports, Rules Decide

- The model returns facts in a fixed schema. Deterministic code, or an adjudicator (a person), decides.
- Document content is untrusted. AI failure or doubt leads to `NEEDS_REVIEW`, never to approval or rejection.
- Every decision stores the facts, model and prompt version behind it.

### VIII. Local First, Cost Aware

- Everything runs in Docker without a Google account before it runs in the cloud.
- Anything billed by the hour has a script that turns it off.

### IX. Secure and Fictional by Default

- Fictional data only. No secrets or service account keys in the repository.
- No real company, insurer, healthcare provider, client or personal names in code, data, documents, images or commit
  messages. Use generic names such as `Sample Medical Clinic`. Technology we use may be named where needed.
- One identity per service, with only the roles listed in `docs/gcp/03-low-level-design.md` 4.10.
- Logs never contain tokens, signed URLs, document text, names or email addresses.

### X. Asynchronous Python

- Backend I/O uses `asyncio`. A library that blocks is called through `asyncio.to_thread`.

## Quality Gates (Definition of Done)

A feature is **Done** when all are true:

1. Spec status is `Implemented` and every acceptance criterion is checked — each one proven by a fast test, or
   listed for the full test round (feature 045) and left unticked.
2. `python scripts/check.py` passes (the fast gate: typecheck, lint, unit tests — whatever the project has).
3. Tests that need more than 10 seconds are listed in feature 045, not written or run now.
4. `docker compose build` succeeds.
5. `specs/memory/progress.md`, `specs/memory/MEMORY.md` and `specs/roadmap.md` are updated.

Also, where the feature touches them:

- Contract tests pass for every producer and consumer of a changed contract.
- The sample scenarios in `tests/samples/` give their expected outcomes (from feature 022 on).
- New cloud resources are in `infra/gcloud/`, and the cost table in `docs/gcp/02-high-level-design.md` is still right.
- Every document named for the change in "Keeping the documents current" (`docs/README.md`) is updated in the same
  feature: the service README, the local guide, the system docs or the GCP HLD, LLD and deployment guide.

## Governance & Amendments

- This constitution supersedes all other docs. Conflicts are resolved in its favor.
- Amend by editing this file in a dedicated change: bump the version (MAJOR = principle removed/redefined,
  MINOR = principle added, PATCH = wording), and record the reason in `specs/memory/decisions.md`.
