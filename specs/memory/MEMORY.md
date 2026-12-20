# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-20)

- **Phase:** 1 (Submit a claim). Phase 0 lacks only 002, continuous integration.
- **Active feature:** none. 000, 001 and 010 to 013 are Implemented.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api with everything a claimant
  needs (draft, upload, submit, list, open documents), and claims-worker sending events;
  adjudicator, ai-agent and web are skeletons.
- **Branch:** `feature/claims-reimbursement-gcp-redesign`. No Google Cloud resources have been created.
- **Next step:** `/spec-new 014`, the web app: sign in, form, upload, claim list.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
