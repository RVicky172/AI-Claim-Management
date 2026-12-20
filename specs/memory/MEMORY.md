# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-20)

- **Phase:** 1 (Submit a claim) is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** none. 000, 001 and 010 to 014 are Implemented.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker sending events,
  and the website for claimants. Adjudicator and ai-agent are skeletons, so claims stay `SUBMITTED`.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** `/spec-new 020` (AI agent), then 021 (adjudicator). Open in between: 002.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
