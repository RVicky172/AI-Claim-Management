# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-21)

- **Phase:** 2 (Adjudication). Phase 1 is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** none; next 022 (outcome saved and shown). 000, 001, 010 to 014, 020 and 021 are Implemented.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker sending events,
  the website for claimants, the AI agent (fake reader in use; Gemini reader built, never called for real) and the
  adjudicator. Outcomes are decided and sent, but claims-api saves them only from 022, so claims stay `SUBMITTED`.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** `/spec-new` for 022. Open in between: 002.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
