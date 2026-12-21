# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-21)

- **Phase:** 2 (Adjudication). Phase 1 is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** 005 (four systems in docs and diagrams; rename the AI service to AI pre-adjudication), In Progress: spec and plan approved (Q1 to Q6, P1 to P4 as proposed), rename done and checked (T001 to T028), commit A waits for the user's go-ahead (T029); built on uncommitted 003 changes. Features 003 (system/local/GCP documentation tracks, numbering, shared detailed design and cloud-only GCP LLD) and 004 (documentation source of truth) are Implemented. 000, 001, 010 to 015 and 020 to 023 are Implemented. Phase 0 lacks 002; Phase 2 is built and its slow tests wait in 045.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), staff review with AI feedback (023), the website for claimants and staff, the AI pre-adjudication service (fake reader in
  use; Gemini reader built, never called for real) and the adjudicator. Every sample ends as expected locally.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** commit A of 005 (T029), then commit B: four systems in docs and diagrams (T030 on). After that, 002 (continuous integration), the remaining Phase 0 feature. Phase 3 (030, Google Cloud) needs the user's go-ahead.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
