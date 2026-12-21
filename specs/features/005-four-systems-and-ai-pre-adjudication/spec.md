# 005 — Four Systems and the AI Pre-Adjudication Service

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 0 · **Created:** 2026-12-21 · **Owner:** Platform

## Summary

The documentation describes one platform made of services, but it does not show which parts belong together, or how
they connect. This feature describes the platform as **four separate systems**: **Claims**, **Integration**, **AI
pre-adjudication** and **Adjudication**. Each one has its own documentation section, and diagrams show how they connect.
It also renames the `ai-agent` service to **AI pre-adjudication** everywhere, code included. The new name says what the
service does: it reads documents and reports facts *before* the adjudicator's rules decide. It never decides itself. The
feature builds on the documentation tracks of feature 003 (system, local, Google Cloud).

The four systems, as proposed (Q1):

| System | Contains | Owns |
| --- | --- | --- |
| Claims | web, claims-api, claims-worker | Claims database, documents bucket, sign-in, the claimant and staff pages |
| Integration | Kafka topics, `shared/contracts`, `shared/eventkit`, outbox, retries, dead letters, replay | Event and API contracts; no business logic |
| AI pre-adjudication | ai-pre-adjudication service, fake and Gemini readers, prompts | Facts read from documents; never a decision |
| Adjudication | adjudicator, rules, AI feedback consumer | Adjudication database, the rules, `claim.adjudicated.v1` |

## User Stories

- **US-1:** As a new contributor, I want to see the four systems and how they connect on one page, so that I know where a
  change belongs before I open any code.
- **US-2:** As a member of one team, I want one documentation section for my system (purpose, services, data it owns,
  what it sends and receives, settings, diagrams), so that I can work without reading the whole platform's documents.
- **US-3:** As a reader of any document, diagram, setting or log, I want the AI service to have one name, "AI
  pre-adjudication", so that nobody thinks it decides claims.
- **US-4:** As a maintainer, I want the diagrams to match the current code and the four systems, so that they can be
  trusted.

## Acceptance Criteria

### Documentation as four systems

- [x] **AC-1:** The documentation index (`docs/README.md`) names the four systems, gives each a one-line purpose, and
      links to one section per system. Shared documents (requirements, users and access, failure handling, glossary) and
      the local and Google Cloud tracks of 003 are still reachable from the index. _(repository test: every link resolves)_
- [x] **AC-2:** Each system's section states, in the same headings for all four: purpose; services and containers it
      contains; data it owns; events and APIs it produces and consumes (linking `shared/contracts/`); what it must never
      do; settings; local and Google Cloud notes; diagrams. _(repository test checks the headings; manual review of the
      content)_
- [x] **AC-3:** One system-context page shows all four systems and every connection between them (each Kafka topic and
      each HTTP call), labelled with the contract that defines it. Every topic in `infra/local/create-topics.sh` and every
      contract file in `shared/contracts/` appears on it. _(repository test compares the lists; manual review)_
- [x] **AC-4:** Each service README states which of the four systems it belongs to and links to that system's section.
      _(repository test)_
- [x] **AC-5:** No content is lost: every heading of the 003 documents survives in the new layout, or the changelog of
      this spec says where it went or why it was removed. _(manual review against the 003 headings list)_

### Diagrams

- [x] **AC-6:** Every diagram in `docs/gcp/diagrams/` (01 to 21) is reviewed against the current code. Each one that is
      wrong, or uses the old name, is corrected in its source (`scripts/draw_diagrams.py` or the `.mmd` file) and drawn
      again. The review result for each diagram (kept, changed, removed) is recorded in this feature's tasks.
      _(manual review)_
- [x] **AC-7:** A new diagram shows the four systems as separate groups, with the services inside them and the
      connections of AC-3. It follows the existing colour key. _(manual review)_
- [x] **AC-8:** Every SVG matches its source: drawing them all again changes no SVG file. _(manual: run the drawing
      script and check `git status`)_

- [x] **AC-15:** No diagram uses Mermaid. Every diagram, including the CI/CD flow in GCP deployment guide 5.5, is drawn
      by `scripts/draw_diagrams.py` in the one box style, which needs only Python. No `.mmd` file, `--mermaid` option or
      ```` ```mermaid ```` block remains, and each converted diagram shows the same content as before (with the corrections
      of AC-6). _(repository test; manual look at each converted diagram)_

### Rename to AI pre-adjudication

Names, as approved (Q2):

| Was | Becomes |
| --- | --- |
| Folder `services/ai-agent` | `services/ai-pre-adjudication` |
| Python package `ai_agent` | `ai_pre_adjudication` |
| Compose service and image `ai-agent` | `ai-pre-adjudication` |
| Settings `AI_AGENT_URL`, `AI_AGENT_AUTH` (adjudicator) | `AI_PRE_ADJUDICATION_URL`, `AI_PRE_ADJUDICATION_AUTH` |
| Contract `shared/contracts/openapi/ai-agent.v1.yaml` | `ai-pre-adjudication.v1.yaml` |
| Text "AI agent" in documents, comments, logs and pages | "AI pre-adjudication" (or "the AI pre-adjudication service") |

- [x] **AC-9:** After the rename, a search for `ai-agent`, `ai_agent`, `AI_AGENT` and `AI agent` (any case) finds no
      match in the repository. The exceptions are this spec, the dated history (`specs/memory/decisions.md`,
      `progress.md`, `learnings.md`, changelogs and result notes of earlier features), one glossary line giving the
      former name, links to the earlier feature folder `specs/features/020-ai-agent/`, and "AI agent" where it means a
      coding assistant such as Claude Code (`CLAUDE.md`, `specs/memory-management.md`), not this service. A repository test enforces this with an explicit allow-list. _(repository test)_
- [x] **AC-10:** No message on the wire changes. Every event and API field name, path, value and Kafka topic stays the
      same, and only descriptions change. Diffing the contracts' JSON Schema and OpenAPI structure, with descriptions
      ignored, shows no difference. No database table or column changes. _(repository test or manual diff)_
- [x] **AC-11:** `python scripts/check.py` passes for every service, including the renamed one, and takes no longer than
      before (under 10 seconds). _(check run)_
- [x] **AC-12:** `docker compose build` succeeds. `docker compose up --build --wait` reports every service healthy,
      including `ai-pre-adjudication` on `127.0.0.1:8090`. Sample `01-dental-approve` submitted by hand ends `APPROVED`.
      _(manual, once; the repeatable end-to-end run is in 045)_
- [x] **AC-13:** The adjudicator refuses to start when `AI_PRE_ADJUDICATION_URL` or `AI_PRE_ADJUDICATION_AUTH` is
      missing, and the error names the new setting. _(unit test)_
- [x] **AC-14:** The glossary defines "AI pre-adjudication" and notes the former name "AI agent". The decision is
      recorded in `specs/memory/decisions.md`. _(manual review)_

## Non-Functional Requirements

- Everything run during this feature finishes within 10 seconds. No slow test is added; slow checks go to 045.
- The rename and the documentation redesign land as separate commits. The rename commit leaves the system working on
  its own.
- No Google Cloud resource is created or changed.
- Fictional names only (Constitution IX).

## Out of Scope

- Any change to behaviour, rules, prompts, events or database structure.
- Renaming the adjudicator, claims-api or web, or the Kafka topics.
- Renaming the folders of earlier feature specs (such as `specs/features/020-ai-agent/`), which are history.
- Creating Google Cloud resources; the Google Cloud names in the plan change only on paper.

## Open Questions

- **Q1** Which services belong to which system? In particular: is claims-worker (the outbox
  sender) part of Claims or of Integration, and is the AI feedback consumer part of Adjudication? _Answer (approved 2026-12-21):_ as in the
  Summary table. claims-worker stays in Claims because it runs from the claims-api image and reads the claims
  database. Integration owns no running service, only Kafka, contracts and `eventkit`.
- **Q2** Are the new names in the AC-9 table right? Folder `ai-pre-adjudication`, package
  `ai_pre_adjudication`, settings `AI_PRE_ADJUDICATION_*`. _Answer (approved 2026-12-21):_ yes. The shorter `ai-preadjudication` is not
  used.
- **Q3** Where do the four system sections live? _Answer (approved 2026-12-21):_ `docs/systems/claims/`,
  `docs/systems/integration/`, `docs/systems/ai-pre-adjudication/`, `docs/systems/adjudication/`, each with a
  `README.md`. The current `docs/system/` folder of shared documents stays, renamed to `docs/shared/` so the two names
  are not confused. `docs/local/` and `docs/gcp/` stay.
- **Q4** Should the detailed design (`docs/system/05-detailed-design.md`) be split up across the four
  system sections? _Answer (approved 2026-12-21):_ yes. Each system gets its part (claims states and tables to Claims, rules to
  Adjudication, the AI reader to AI pre-adjudication, outbox, events and retries to Integration), so that no single
  document has to be kept in step with four.
- **Q5** Should the AI service's team, "AI", also be renamed (for example "AI pre-adjudication
  team") in the ownership tables? _Answer (approved 2026-12-21):_ no. "AI team" stays as the team name.
- **Q6** This feature builds on uncommitted 003 changes. Should those be committed first, so
  that 005 starts from a clean tree? _Answer (approved 2026-12-21):_ the user chose to build on top without committing (2026-12-21). The
  first task checks that `python scripts/check.py` passes on the 003 state before anything changes.

## Changelog

- 2026-12-21 — Created.
- 2026-12-21 — Approved; the user accepted the proposed answers to Q1 to Q6.
- 2026-12-21 — AC-9: two more exceptions found in T020 to T024. Links to the kept folder `020-ai-agent`, and "AI agent"
  meaning a coding assistant (Claude Code), which is not this service.
- 2026-12-21 — AC-15 added: the user asked for no Mermaid diagrams and chose to convert all ten (02, 03, 10 to 14, 17,
  19 and the CI/CD flow) to the Python box style, removing Mermaid with its Node.js and Chrome step.
- 2026-12-21 — AC-5, where content went: `docs/system/` became `docs/shared/`. `05-detailed-design.md` was split and
  deleted; its title "4. Detailed design" is the only heading removed. Its intro and step table went to
  `docs/systems/README.md`. 4.1 to 4.3 went to Claims and 4.5 to Integration. 4.4 became "4.4 Claims database" (Claims)
  and "4.4 Adjudication database" (Adjudication). 4.6 and 4.12 went to Adjudication. 4.7 went to AI pre-adjudication, as
  "4.7 AI pre-adjudication". 4.8 became "6.8 Code structure inside a service" in `docs/shared/02-repository-and-teams.md`.
  Renamed: "9.6 AI pre-adjudication locally" and "Shared documentation". The glossary became `05-glossary.md` to close
  the gap. 105 of 106 headings matched.
