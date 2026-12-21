# 004 — Documentation Source of Truth

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 0 · **Created:** 2026-12-21 · **Owner:** Platform

## Summary

Make it clear which repository document is authoritative for each kind of technical information, so contributors can
update the right file and avoid conflicting copies as the platform approaches production.

## User Stories

- **US-1:** As a contributor, I want to know which document is authoritative for a topic so that I can update it
  without creating conflicting guidance.
- **US-2:** As a service owner, I want service details and interface definitions to have clear owners so that changes
  stay consistent across services and environments.
- **US-3:** As an operator, I want environment and architecture guidance to point to its canonical documents so that
  I can distinguish production guidance from local behavior.

## Acceptance Criteria

- [x] **AC-1:** The documentation landing page maps at least five topics—system requirements and policies, API/event
      contracts, service-specific behavior/settings, local runtime, and Google Cloud architecture/deployment—to one
      canonical repository location each. _(manual review)_
- [x] **AC-2:** The source map identifies the service README as canonical for each of the four backend/web services
      and shared eventkit; claims-worker is identified under claims-api. _(manual review against service folders)_
- [x] **AC-3:** Exact API and event schemas are identified as canonical in `shared/contracts/`, with documentation
      entry points linking to that source rather than presenting a competing schema. _(link and manual review)_
- [x] **AC-4:** The source map identifies the system, local, and Google Cloud tracks for their respective guidance,
      and names at least four change types with the canonical documents to update. _(manual review)_
- [x] **AC-5:** The source-of-truth guidance is consistent with the existing documentation indexes and service
      READMEs; all local Markdown destinations and heading anchors resolve. _(repository-wide link check)_

## Non-Functional Requirements

- Keep Markdown in the repository as the canonical documentation source.
- Do not add a documentation platform or dependency.
- Keep current local-first and cloud-safety guidance accurate.

## Out of Scope

- Publishing an external documentation website.
- Rewriting service documentation or application behavior beyond what is needed to resolve conflicting source
  declarations.
- Creating production operations runbooks; those can be planned separately.

## Open Questions

- None. This draft scopes the change to documenting ownership and canonical sources in the existing repository.

## Changelog

- 2026-12-21 — Created as a draft after the user chose to clarify documentation sources of truth.
- 2026-12-21 — User approved the scope: repository Markdown remains canonical; no external docs platform or runbooks.
- 2026-12-21 — User approved the plan; tasks created and implementation started.
- 2026-12-21 — Added the source map and verified all five criteria. Fast checks, Compose build and repository Markdown
  link/anchor validation passed; no cloud actions or commit.
