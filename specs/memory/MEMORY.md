# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-20)

- **Phase:** 2 (Adjudication). Phase 1 is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** 021 adjudicator, In Progress; plan approved, tasks written, no code yet. 000, 001, 010 to 014 and 020 are Implemented.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker sending events,
  the website for claimants, and the AI agent (fake reader in use; Gemini reader built, never called for real). The
  adjudicator is a skeleton, so claims stay `SUBMITTED`.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** `/spec-implement 021`, starting with T010. Open in between: 002.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
