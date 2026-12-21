# 015 — UI Refresh · Tasks

**Plan:** `./plan.md`

## Setup

- [x] **T001** — Add Tailwind, the Vite plugin, `@/` alias and the shadcn helpers; record in `specs/tech-stack.md` and
      D-030 · files: `package.json`, `vite.config.ts`, `tsconfig.json`, `src/styles.css`, `src/lib/utils.ts`
- [x] **T002** — shadcn components in `src/components/ui/` · test: `csp.test.ts`

## Core

- [x] **T010** — App shell: header, nav with `aria-current`, layout widths · test: `App.test.tsx`
- [x] **T011** — Shared parts (`parts.tsx`): Page, ErrorBox as Alert, Status as Badge, NotFound · test: all
- [x] **T012** — Sign-in page as a centred card
- [x] **T013** — Claimant pages: list, claim page, new claim form, summary, finish, progress · test: claims, new-claim,
      outcome tests
- [x] **T014** — Staff pages: list, review page in two columns, AI result table, decision form · test: review tests

## Verify

- [x] **T090** — `services/web/README.md` and `specs/architecture.md`: where the components live.
- [x] **T091** — `python scripts/check.py` and `docker compose build web`; record the numbers.
- [x] **T092** — Tick ACs, Status `Implemented`, roadmap, progress, MEMORY.

**Result (2026-12-21):** all tasks done in one session. 10 components in `src/components/ui/`, every page rebuilt;
112 web tests (106 kept unchanged, 6 new: current page in the header, policy guard), each new test proven by a
deliberate break. Build: one CSS file of 30 KB (6.5 KB gzip), JS 407 KB (125 KB gzip), no inline style. The web image
rebuilt and served with the unchanged policy. Not seen in a browser: extension not connected (045).

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T002, T011–T014 |
| AC-2 | T010 |
| AC-3 | T011 |
| AC-4 | T014 |
| AC-5 | T010–T014 |
| AC-6 | T002 |
| AC-7 | T001, T002 |
| AC-8 | T091 |
