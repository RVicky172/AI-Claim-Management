# 014 — Web App for Claimants · Tasks

**Plan:** `./plan.md`

- [x] **T010** — Settings, sign-in, API calls and types from the contract · files: `settings.ts`, `session.ts`, `api.ts`,
      `api-types.ts` · test: `api.test.ts`, `session.test.ts`, `contract.test.ts`
      _Result 2026-12-20: The gate compares a fingerprint of the contract, so it needs no generator._
- [x] **T020** — Limits and sending a claim · files: `check-claim.ts`, `send-claim.ts` · test: `check-claim.test.ts`,
      `new-claim.test.tsx`
      _Result 2026-12-20: Same key after a failure, only missing files sent again._
- [x] **T030** — Pages: sign-in, list, new claim, one claim, finish a draft · test: `App.test.tsx`, `claims.test.tsx`,
      `new-claim.test.tsx`
      _Result 2026-12-20: JavaScript is 102 KB compressed; the limit is 250 KB._
- [x] **T040** — Settings at start and security headers · files: `nginx.conf.template`, `Dockerfile`, `compose.yaml` · test:
      `contract.test.ts`
- [x] **T090** — Click through once with the real local system
      _Result 2026-12-20: Done by a throwaway script in Edge, 360 pixels wide: sign in by keyboard, reload, sample 01 until the
      list, open a document, a file that is not a PDF, a draft, sign out. No page scrolls sideways. It showed that a refused draft
      had no way forward; fixed._
- [x] **T091** — Update documents, roadmap and memory; tick the proven criteria
      _Result 2026-12-20: Website checks take about 4 s, all projects together about 4 s. Browser tests are listed under 045._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-20, AC-23 (setting) | T010, T030 |
| AC-5, AC-6, AC-8, AC-9 | T020, T030 |
| AC-7, AC-10, AC-11, AC-12, AC-13, AC-14, AC-15 (labels, messages), AC-21, AC-22 | T030 |
| AC-18, AC-19 | T040 |
| AC-15, AC-16, AC-17, AC-23 (browser) | 045 |
