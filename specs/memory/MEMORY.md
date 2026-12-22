# Project Memory — Index

> Read this first every session. Keep ≤ 40 lines. Rules: `specs/memory-management.md`.

## Current State (2026-12-22)

- **Phase:** Phases 0, 1 and 2 are built. Their slow tests wait in 045.
- **Active feature:** 030 (cloud foundation, Terraform): T001 to T034 done and tested with a stand-in, not committed. 000 to 005, 010 to 015 and 020 to 023 are Implemented; 002 (continuous integration) was the last.
- **Exists:** design, contracts, sample claims, local platform, `shared/eventkit`, claims-api, claims-worker (sends
  events, saves outcomes, reports stuck claims), staff review with AI feedback (023), the website for claimants and staff, the AI pre-adjudication service (fake reader in
  use; Gemini reader built, never called for real) and the adjudicator. Every sample ends as expected locally.
- **Branch:** `main`, in a public repository since 2026-12-22 (D-039). No Google Cloud resources have been created.
- **Next step:** 030 T040: push after the user's go-ahead. T041 is the user's: Google account and project. Creating anything on Google Cloud needs the user's go-ahead each time.
- **GitHub:** six checks must pass before a pull request is merged into `main`; the owner may push directly (D-040).
- **Naming rule:** no real organisation or personal names anywhere (Constitution IX).
- **Blockers:** none

## Files

- [decisions.md](decisions.md) — append-only decision log (why we chose X)
- [progress.md](progress.md) — session log, newest first
- [learnings.md](learnings.md) — gotchas and non-obvious fixes
