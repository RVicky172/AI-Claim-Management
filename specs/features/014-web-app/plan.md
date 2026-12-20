# 014 — Web App for Claimants · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Four pages, one small router.** Sign in, list (`/`), new claim (`/claims/new`) and one claim (`/claims/ID`). With so few
addresses, about 30 lines of our own replace a router library.

**§2 Signing in.** The Firebase library signs in and renews the token. It keeps the session in the browser tab
(`browserSessionPersistence`), so closing the tab signs out. Only `session.ts` knows Firebase; tests use a pretended one.

**§3 One place talks to the API.** `api.ts` adds the token, tries once more with a new token after a 401, and turns every problem
answer into one kind of error with code, fields and trace ID. Its types come from the contract. `npm run api-types` writes them
to `api-types.ts` together with a fingerprint of the contract; a test compares the fingerprint, so an outdated file fails the gate.

**§4 Sending a claim** is a small program of its own, `send-claim.ts`, without any React:

> create (or repeat with the same key) → send the missing files → submit

The key is made when the claimant confirms, and stays the same for "Try again". The API answers a repeated creation with
addresses for the missing files only, so trying again from the start is always right. Changing a field after a failure makes a new
key. "Finish this claim" uses the same program from the second step, with addresses from `upload-urls`.

Files are sent with `XMLHttpRequest`, because `fetch` cannot report progress.

**§5 The form.** `check-claim.ts` holds the limits of FR-2 and FR-3 as plain functions. Dollars become cents by working with
the text, never with decimal numbers, because `180.15 * 100` is not exact. Form, summary and sending are three views of one
page, so going back keeps everything, the chosen files included.

**§6 Settings at start.** nginx fills them in when the container starts and serves them as `/config.json`. The same values build the
list of addresses the browser may talk to (Content Security Policy). Tried on 2026-12-20: works with the image we use.

**§7 Look.** One plain CSS file with system fonts. Each status has a word and a colour, never only a colour.

## Files

| File in `services/web/` | Change | Purpose |
| --- | --- | --- |
| `src/main.tsx`, `App.tsx` | modify | Start, pages, header with "Sign out" |
| `src/router.tsx` | new | Addresses and links |
| `src/session.ts` | new | Firebase |
| `src/api.ts`, `src/api-types.ts` | new | Calls; generated types |
| `src/problems.ts` | new | Error codes in plain words |
| `src/features/sign-in/` | new | Sign-in page |
| `src/features/claims/` | new | List, one claim, form, summary, sending; `check-claim.ts`, `send-claim.ts` |
| `src/styles.css` | new | Look |
| `src/**/*.test.ts(x)` | new | Small tests |
| `scripts/api-types.mjs` | new | Makes `api-types.ts` |
| `nginx.conf` → `nginx.conf.template`, `Dockerfile` | modify | Settings at start, security headers |
| `package.json`, `package-lock.json`, `README.md` | modify | Libraries, commands |
| `compose.yaml` | modify | Settings of `web` |

The API does not change.

## Data Structures & Interfaces

```ts
type Settings = { apiUrl: string; storageUrl: string; firebase: { apiKey: string; projectId: string; emulatorUrl?: string } };

class ApiError extends Error { status: number; code: string; fields: { field: string; message: string }[]; traceId?: string }

function toCents(text: string): number | undefined;            // "180.50" → 18050
function checkClaim(draft: ClaimDraft, today: Date): FieldErrors;
async function sendClaim(api: Api, draft: ClaimDraft, key: string, report: (step: Step) => void): Promise<Claim>;
async function finishClaim(api: Api, claim: Claim, files: File[], report: (step: Step) => void): Promise<Claim>;
```

## New libraries

| Library | Where | Why |
| --- | --- | --- |
| `firebase` (only its sign-in part) | In the website | Already approved. With React 95 KB compressed; the limit is 250 KB. |
| `@testing-library/react`, `/dom`, `/user-event` | Tests only | Test pages the way people use them: by label and button |
| `jsdom` | Tests only | A pretended browser, so no real one has to start |
| `openapi-typescript` | Run when the contract changes, not installed | Makes the types. It does not accept our TypeScript version as an installed library, but works on its own. |

## Test Approach

Small tests only (D-022). In the trial a page test took about 1 second, starting included.

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-2, AC-3, AC-23 | `App.test.tsx`, `sign-in.test.tsx` | unit |
| AC-4, AC-11 | `api.test.ts` | unit |
| AC-5, AC-6 | `check-claim.test.ts`: both sides of each limit | unit |
| AC-7, AC-8, AC-10, AC-22 | `new-claim.test.tsx` | unit |
| AC-9, AC-21 | `send-claim.test.ts`: fails at each step, then again | unit |
| AC-12, AC-13, AC-14 | `claims.test.tsx` | unit |
| AC-15 | Labels and messages in the page tests | unit, 045 |
| AC-16, AC-17 | Full test round | 045 |
| AC-18, AC-19 | `nginx.test.ts`: every setting is used, none is written into the code | unit |
| AC-20 | `api-types.test.ts`: fingerprint | unit |
| Size | Read from the build and noted in `tasks.md` | manual |

Before the push I click through sample 01 once by hand in a real browser.

## Risks & Mitigations

- **Clocks and time zones:** "not in the future" uses the day where the claimant is. The API is a little more generous, so it never
  refuses what the website accepts.
- **Page closed while sending:** the browser warns first. If it happens anyway, the draft can be finished from the list (AC-21).
- **No browser tests until 045:** layout mistakes may stay unnoticed for longer. The click-through finds the obvious ones.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Small tests now; AC-15 (part), AC-16, AC-17 in 045 |
| III. Small dependencies | ⚠️ | Four test libraries need approval, see above |
| IV. Memory maintained | ✅ | D-023 |
| V. Independent services | ✅ | Only `services/web` and its part of `compose.yaml` |
| VI. Events never lost | — | Not touched |
| VII. AI reports, rules decide | — | Not touched |
| VIII. Local first | ✅ | Runs against the local system |
| IX. Secure and fictional | ✅ | No secret in the website; strict list of addresses; session ends with the tab |
| X. Asynchronous Python | — | No Python |
