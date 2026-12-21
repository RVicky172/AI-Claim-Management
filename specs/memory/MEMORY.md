# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-21)

- **Phase:** 2 (Adjudication). Phase 1 is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** none. 000, 001, 010 to 014 and 020 to 023 are Implemented. Phase 2 is built; its slow tests wait in 045.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), staff review with AI feedback (023), the website for claimants and staff, the AI agent (fake reader in
  use; Gemini reader built, never called for real) and the adjudicator. Every sample ends as expected locally.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** choose: 002 (continuous integration) or Phase 3 (030, Google Cloud; needs the user's go-ahead).
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
