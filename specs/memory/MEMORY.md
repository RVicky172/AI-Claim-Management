# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-22)

- **Phase:** 2 (Adjudication). Phase 1 is built. Phase 0 lacks only 002, continuous integration.
- **Active feature:** 002 (continuous integration): spec and plan approved, T010 to T031 done locally (workflows, tests, documents), not pushed. 005 (four systems in docs and diagrams; AI service renamed to AI pre-adjudication) is Implemented: committed (89c62bb, efda8d8). 000 to 001, 003 to 005, 010 to 015 and 020 to 023 are Implemented. Phase 0 lacks 002; Phase 2 is built and its slow tests wait in 045.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), staff review with AI feedback (023), the website for claimants and staff, the AI pre-adjudication service (fake reader in
  use; Gemini reader built, never called for real) and the adjudicator. Every sample ends as expected locally.
- **Branch:** `main`, in a public repository since 2026-12-22 (D-039). No Google Cloud resources have been created.
- **Next step:** 002, T040: commit and push after the user's go-ahead. Phase 3 (030, Google Cloud) needs the user's go-ahead.
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
