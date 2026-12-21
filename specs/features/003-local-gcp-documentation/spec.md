# 003 — Local and Google Cloud Documentation

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 0 · **Created:** 2026-12-21 · **Owner:** Platform

## Summary

Organize the project documentation into clear system, local-development/testing and Google Cloud tracks. Give shared
system information its own folder, and number each track's documents in its own reading order. Make each track describe
its services and runtime accurately, with the Google Cloud HLD and LLD in the GCP track. This lets contributors find
current guidance without mixing local stand-ins with cloud deployment design.

## User Stories

- **US-1:** As a developer, I want one local documentation set for setup, development, and testing so that I can work
  without needing a Google Cloud account.
- **US-2:** As a cloud operator, I want a separate Google Cloud documentation set, including its HLD and LLD, so that
  I can understand and deploy the cloud architecture without confusing it with local stand-ins.
- **US-3:** As a contributor to a service, I want its documentation to describe its current responsibility, interfaces,
  configuration, and local workflow so that I can change it without relying on stale instructions.
- **US-4:** As a contributor, I want clear rules for which docs to update when a service, contract, local runtime, or
  cloud resource changes so that documentation remains aligned as the application grows.
- **US-5:** As a contributor, I want system, local and Google Cloud documents in separately numbered folders so that
  reading order and future document additions are easy to manage.

## Acceptance Criteria

- [x] **AC-1:** The documentation landing page presents shared/system, local development and testing, and Google Cloud
      documentation as distinct paths, and gives each a clear reading order. _(manual review)_
- [x] **AC-2:** A developer can follow the local path from prerequisites through startup, service development, checks,
      tests, and troubleshooting without needing a Google Cloud account or executing cloud commands. _(manual review)_
- [x] **AC-3:** Local documentation identifies each local service/container and its Google Cloud stand-in, and states
      the material behavioral differences that local tests cannot prove. _(manual review against compose and infra/local)_
- [x] **AC-4:** The Google Cloud path contains distinct HLD and LLD documentation covering the cloud services, data and
      event flows, identities, network boundaries, persistence, runtime settings, observability, and deployment
      considerations. _(manual review against the service implementations and cloud plan)_
- [x] **AC-5:** Every backend service and the web app has documentation for its responsibility, owned data or state,
      contracts, settings, and service-specific development/check command; shared runtime roles such as claims-worker
      are documented under the service that contains them. _(manual review against service folders and contracts)_
- [x] **AC-6:** Documentation links resolve, and commands presented as currently runnable are checked against the
      repository; planned cloud commands and behavior are clearly identified as planned until implemented.
      _(link/command check and manual review)_
- [x] **AC-7:** The documentation landing page records which docs must change when service behavior, contracts,
      local infrastructure, or Google Cloud architecture changes. _(manual review)_
- [x] **AC-8:** Shared requirements, repository ownership, user/access and failure-handling documents live in
      `docs/system/`, with filenames numbered consecutively from `01` and a system README listing them in that order.
      _(manual review and link check)_
- [x] **AC-9:** Local and GCP document filenames and their track README lists are consecutively numbered from `01`
      within each track, with no gaps; all cross-links resolve. Existing section anchors remain stable and are
      documented as section references, separate from track file numbering. _(manual review and link check)_
- [x] **AC-10:** Behaviour that is the same in every environment (API, upload, states, tables, events, rules, AI
      agent, human review) is in `docs/system/05-detailed-design.md`; the GCP LLD holds only Google Cloud specifics
      (Cloud Run, identities, observability, Cloud Storage, Cloud SQL, Managed Kafka, configuration and secrets,
      Gemini). Section numbers 4.1 to 4.12 keep their meaning. _(manual review and link check)_

## Non-Functional Requirements

- Local development and tests remain the default path and must not require billable Google Cloud resources.
- Documentation uses the repository's fictional-data and cloud-safety rules.
- Avoid duplicating shared requirements and contracts across the two environment tracks.

## Out of Scope

- Changing application behavior, infrastructure, deployment scripts, or cloud resources.
- Certifying Google Cloud commands or services by executing them.
- Writing cloud deployment automation.

## Open Questions

- **Q1** (resolved 2026-12-21; superseded by Q2) Should track-specific documents move into `docs/local/` and
  `docs/gcp/`, or should the existing numbered files remain at the root with the landing page providing the
  separation? _Original answer:_ use `docs/local/` and `docs/gcp/`, retaining shared/system docs at the root.
- **Q2** (resolved 2026-12-21) Should shared/system docs also move, and how should track files be numbered? _Answer:_
  put shared system docs in `docs/system/`, and number filenames sequentially within each of the system, local and GCP
  folders. Each folder README presents that same order. Keep current section anchors stable.

## Changelog

- 2026-12-21 — Created as a draft from the documentation-separation request. The file layout is awaiting user
  confirmation.
- 2026-12-21 — Q1 resolved: use `docs/local/` and `docs/gcp/`; the spec remains Draft pending approval.
- 2026-12-21 — User approved the scope and folder layout.
- 2026-12-21 — Plan and task list approved by user instruction; implementation started.
- 2026-12-21 — Implemented. All seven acceptance criteria verified: local/GCP tracks, service mapping, links and anchors;
  repository fast gate and Compose image build passed.
- 2026-12-21 — Reopened at the user's request to add a separate numbered system-docs folder and sequential per-track
  filenames/reading orders. Q2 resolved; implementation resumed.
- 2026-12-21 — Moved shared docs to the numbered system track, renumbered local/GCP files, updated current references,
  and verified all nine criteria. Repository Markdown destinations/anchors, fast checks and all Compose image builds
  passed; no cloud actions or commit.
- 2026-12-21 — Reopened at the user's request ("continue") to split the LLD: shared behaviour into
  `docs/system/05-detailed-design.md`, Google Cloud specifics (new sections 4.13 to 4.17) in the GCP LLD. AC-8
  reworded for the fifth system document; AC-10 added and verified.
