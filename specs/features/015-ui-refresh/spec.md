# 015 — UI Refresh with shadcn/ui and Tailwind

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 1 · **Created:** 2026-12-21 · **Owner:** Web

## Summary

The website works, but it is a single column of plain HTML with hand-written CSS. Staff compare tables, claimants scan
lists, and both see status at a glance only through small grey pills. This feature gives the whole web app one design
system: shadcn/ui components (copied into the repository, built on Tailwind CSS) for buttons, fields, cards, badges,
tables and alerts, a proper app header with navigation and icons, and wider layouts where staff need them. Behaviour,
texts, routes and API calls stay exactly as they are.

## User Stories

- **US-1:** As a claimant, I want a clear, modern page with my claims as easy-to-scan cards so that I see each status at
  once.
- **US-2:** As an adjudicator, I want the claim, the AI result and my decision form laid out side by side on a wide
  screen so that I can compare them without scrolling back and forth.
- **US-3:** As any user, I want the site to stay usable with a keyboard, a screen reader and on a phone.

## Acceptance Criteria

- [x] **AC-1:** Every page uses the shared components in `src/components/ui/` (button, input, textarea, native select,
      label, card, badge, alert, table); no page keeps its own one-off button or field styling. _(review)_
- [x] **AC-2:** The header shows the product name with an icon, the staff navigation for staff, the signed-in email and a
      sign-out button; the current section is marked with `aria-current="page"`. _(unit)_
- [x] **AC-3:** Claim status is a coloured badge with its name in words for all five statuses, so colour is never the
      only sign. _(unit: existing tests keep reading the status text)_
- [ ] **AC-4:** On screens 1024 pixels wide or more, the review page shows the claim details and documents beside the AI
      result and decision; below that it is one column. Pages stay usable 360 pixels wide. _(review; 045 for a browser
      check)_ Built as specified; not yet seen in a browser (the extension was not connected): 045.
- [x] **AC-5:** All texts, labels, roles, focus moves, live regions and error messages stay as they are: every existing
      web test passes unchanged except for markup details (class names) it relied on. _(unit)_
- [x] **AC-6:** The built site still works under the unchanged Content-Security-Policy (`style-src 'self'`, no fonts or
      scripts from elsewhere): the build produces one static CSS file and no inline `<style>`; fonts come only from the site itself (`font-src 'self'`). _(unit on the build
      output)_
- [x] **AC-7:** Focus is always visible (a ring on every control), and text contrast is at least 4.5:1 for body text in
      the chosen colours. _(review)_
- [x] **AC-8:** `python scripts/check.py web` stays under 10 seconds and `docker compose build web` succeeds. _(gate)_

## Non-Functional Requirements

- Dependencies: Tailwind CSS 4 with its Vite plugin, `class-variance-authority`, `clsx`, `tailwind-merge`,
  `@radix-ui/react-slot`, `lucide-react` (icons). shadcn/ui itself is not a dependency: its component code is copied in.
- One typeface, Geist and Geist Mono (SIL Open Font License), bundled with the site from `@fontsource-variable`. The
  policy gains only `font-src 'self'`; no font or style is loaded from anywhere else.
- Native form controls stay (native `select`, radio and file inputs), so keyboard and screen-reader behaviour do not change.

## Out of Scope

- Dark mode, new pages, new wording, changes to the API or to what each role may see.
- Replacing native controls with custom pop-up widgets (select menus, date pickers).

## Open Questions

- **Q1** (resolved 2026-12-21 by the user) Which library? _Answer:_ shadcn/ui with Tailwind.
- **Q2** (resolved 2026-12-21 by the user) Spec first? _Answer:_ a short spec, approved with the request, then build.

## Changelog

- 2026-12-21 — Created and approved (user's request: improve the UI with a component library; D-030).
- 2026-12-21 — Implemented. AC-4 waits for a browser check in 045.
- 2026-12-21 — Second look after user feedback ("boring, not professional"): dark sidebar with a lime accent
  (near-black and lime palette), Geist typeface bundled with the site, policy gains `font-src 'self'` (AC-6 updated).
