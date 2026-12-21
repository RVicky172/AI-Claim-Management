# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-21)

- **Phase:** 2 (Adjudication). Phase 1 is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** 023 (human review): plan approved, tasks written, In Progress. 000, 001, 010 to 014 and 020 to 022 are Implemented.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), the website for claimants with outcomes, the AI agent (fake reader in
  use; Gemini reader built, never called for real) and the adjudicator. Every sample ends as expected locally.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** `/spec-implement 023`, starting with T010 (contract, its own change). Open in between: 002.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
