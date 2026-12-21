# 015 — UI Refresh · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved

## Approach

§1 **Tooling.** Add Tailwind 4 through `@tailwindcss/vite`; `src/styles.css` becomes the Tailwind entry with the theme
(colours as CSS variables, shadcn naming: `--primary`, `--muted`, `--destructive`…) and a few base rules. Path alias `@/`
→ `src/` as shadcn expects.

§2 **Components.** `src/components/ui/` holds the shadcn components, adapted to native elements: `button`, `input`,
`textarea`, `native-select`, `label`, `card`, `badge`, `alert`, `table`, `separator`. `src/lib/utils.ts` holds `cn()`.

§3 **Shell.** `App.tsx`: sticky header with icon, staff nav (`aria-current`), user email and sign-out; main width
`max-w-3xl` for claimant pages, `max-w-6xl` for staff pages.

§4 **Pages.** Each page swaps its markup for the components; texts, roles, IDs and handlers stay. Lists stay `ul`/`li`
(tests and screen readers rely on them), rendered as cards. The review page uses a two-column grid from `lg`.

§5 **CSP.** A unit test reads the built CSS? Building in a unit test is slow, so instead a test asserts no component uses
`style=` strings and `index.html` has no `<style>`; the build itself is checked by `docker compose build web`.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-2 | `App.test.tsx`: nav link has `aria-current` on `/reviews` | unit |
| AC-3 | `claims.test.tsx` reads badge text (`data-slot="badge"` instead of `.status`) | unit |
| AC-5 | all existing tests | unit |
| AC-6 | `csp.test.ts`: no `<style>` in `index.html`, no `dangerouslySetInnerHTML` or inline style strings in `src` | unit |
| AC-8 | gate and image build | gate |

## Risks & Mitigations

- Tailwind's Vite plugin and Vitest: CSS is not processed in jsdom tests (`css: false` default) — no slowdown.
- Dependency versions must work with Vite 8 and React 19: check `npm install` output for peer warnings.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| Spec before code | ✅ | This spec, approved by the user's request |
| Test-gated delivery | ✅ | Existing tests kept; two new ones |
| Small dependencies | ✅ | Six small packages, recorded in tech-stack and D-030 |
| Memory maintained | ✅ | D-030, progress entry |
