# Decision Log

Append-only. Newest at the bottom. To reverse a decision, add a new entry that says `Supersedes D-00X`.

Format:

```
## D-00X — Title (YYYY-MM-DD)
**Context:** … **Decision:** … **Alternatives:** … **Consequences:** …
```

---

## D-001 — Adopt spec-driven development (2026-12-20)

**Context:** Work is done across many sessions, by people and AI agents that don't remember earlier sessions.
**Decision:** Every feature goes Specify → Plan → Tasks → Implement → Verify (`specs/workflow.md`), gated by the
Definition of Done in `specs/constitution.md`; durable project memory lives in the committed `memory/` folder.
**Alternatives:** ad-hoc issues/PR descriptions only; an external tracker.
**Consequences:** Specs and memory are part of every feature's diff; `/spec-*` commands drive the stages.

## D-002 — Redesign as a claims reimbursement platform (2026-12-20)

**Context:** The user asked to turn the earlier document uploader into a specific, event-driven claims system on Google
Cloud. The request was dictated; "educator/education" is read as "adjudicator/adjudication".
**Decision:** Services web, claims-api (with claims-worker), adjudicator and ai-agent, connected by Kafka.
**Alternatives:** Extend the uploader. **Consequences:** The earlier app is removed (D-009).

## D-003 — Monorepo with independent services (2026-12-20)

**Context:** The user wants independent teams to work on different services.
**Decision:** One repository; each service has its own lockfile, database, image, tests and pipeline. Services share
only `contracts/` and the small `libs/eventkit`.
**Alternatives:** One repository per service (contract changes are slower to coordinate); one `uv` workspace (shared
lockfile). **Consequences:** Some repetition between services is accepted.

## D-004 — Managed Kafka, created only for demos (2026-12-20)

**Context:** The user requires Kafka. The smallest cluster costs about $0.23 per hour; the trial credit is $300.
**Decision:** Kafka in Docker for development; Managed Kafka created and deleted around demos. The outbox holds events
while it is off. **Alternatives:** Pub/Sub; a permanent cluster; Kafka on a VM (kept as fallback).
**Consequences:** A demo needs about 45 minutes of preparation.

## D-005 — Kafka consumers run on Cloud Run worker pools (2026-12-20)

**Context:** Consumers pull and receive no HTTP requests. **Decision:** Worker pools, scaled manually.
**Alternatives:** Cloud Run service with a minimum instance; GKE. **Consequences:** No built-in autoscaling.

## D-006 — AI reports facts, rules decide, plus NEEDS_REVIEW (2026-12-20)

**Context:** The user asked for approve or reject. An AI outage or unreadable photo is neither.
**Decision:** The agent extracts facts; ordered rules decide; failures and doubt go to `NEEDS_REVIEW`.
**Alternatives:** The model decides. **Consequences:** A reviewer feature is needed (040).

## D-007 — Two databases on one Cloud SQL instance (2026-12-20)

**Context:** The user is open to a separate database for adjudication. **Decision:** Separate databases and users on one
small instance. **Alternatives:** One shared database; two instances. **Consequences:** They share capacity and fail together.

## D-008 — Gemini through Google Cloud (2026-12-20)

**Context:** Trial credit excludes partner models and the Gemini Developer API. **Decision:** `gemini-3.5-flash-lite`,
set by configuration. **Alternatives:** A larger Flash model, if evaluation shows a need.
**Consequences:** Model quality is unproven until feature 020 runs the sample scenarios.

## D-009 — Earlier uploader removed; no real names in the repository (2026-12-20)

**Context:** The user wants a pure learning project with no link to any organisation.
**Decision:** The uploader was deleted on this branch after a verified backup was made outside the repository. Real
organisation and personal names are banned everywhere (Constitution IX, version 1.1.0). Sample providers were renamed.
**Alternatives:** Keep it in a `legacy/` folder. **Consequences:** Older commits and `main` still hold the previous
application until this branch is merged; commits keep it even then unless history is rewritten.

## D-010 — Demo policy values confirmed (2026-12-20)

**Context:** Open questions Q2 and Q3 of feature 000. **Decision:** `NEEDS_REVIEW` is a third outcome. Currency USD,
180-day claim window, automatic approval up to $1,000.00. **Alternatives:** none requested.
**Consequences:** All three are configuration in the adjudicator except currency, which the contracts fix.

## D-011 — Biome for web lint and format (2026-12-20)

**Context:** The plan requires lint and format checks for the web app but named no tool.
**Decision:** Biome, development only. **Alternatives:** ESLint with Prettier: two tools and several plugins.
**Consequences:** It also formats Markdown in `apps/web`.
