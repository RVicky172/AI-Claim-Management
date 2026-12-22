# 014 — Web App for Claimants

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 1 · **Created:** 2026-12-20 · **Owner:** Web

## Summary

The first part of the system that people can see. A claimant signs in, fills in a short form, adds 1 to 3 documents, checks
everything once more and submits. A list shows all their claims, and a page shows one claim with its history and documents.
The website only talks to the claims API, to Firebase for signing in, and to Cloud Storage for the files. It decides nothing:
every rule is checked again by the API.

## User Stories

- **US-1:** As a claimant, I want to sign in with my email address and password.
- **US-2:** As a claimant, I want to enter a claim with its documents in a few minutes, and see mistakes before I send it.
- **US-3:** As a claimant, I want to check everything before submitting, because I cannot change it afterwards.
- **US-4:** As a claimant, I want to see all my claims, where each one stands, and the documents I sent.
- **US-5:** As a claimant with a bad connection, I want to try again without creating the claim twice.

## Acceptance Criteria

_(unit)_ = small test with a pretended API, part of the 10-second gate. _(045)_ = needs a browser and the running system; it
stays unticked until the full test round. While building, I also click through the website once by hand.

### Signing in

- [x] **AC-1:** Without being signed in, every address of the website shows the sign-in page. After signing in, the address that
      was asked for opens. _(unit)_
- [x] **AC-2:** A wrong password and an unknown email address show the same message. There is no "create account". _(unit)_
- [x] **AC-3:** "Sign out" is on every page. Afterwards no claim data is left on the screen. _(unit)_
- [x] **AC-4:** If the API answers 401, the website asks for a new token once and repeats the request; if that fails too, it shows
      the sign-in page. _(unit)_
- [ ] **AC-23:** The session lives only in the browser tab: closing it signs out, reloading the page does not. _(unit for the
      setting; 045 in a browser)_

### Entering a claim

- [x] **AC-5:** The form has the four required fields, the optional description, and 1 to 3 files (FR-2, FR-3). Amounts are entered
      in dollars, such as `180` or `180.50`, and sent as exact cents. _(unit)_
- [x] **AC-6:** The limits of the API are checked before sending: required fields, amount from $0.01 to $100,000, no future date,
      file type, 5 MiB per file, 10 MiB together, no empty file. Each message stands beside its field. _(unit)_
- [x] **AC-7:** Before submitting, a summary shows all values and files and says that nothing can be changed afterwards. The
      claimant can go back without losing what was entered, or confirm. _(unit)_
- [x] **AC-8:** After confirming, the website creates the claim, sends the files and submits, showing the step and the progress of
      each file. The button cannot be pressed twice. _(unit)_

### When something goes wrong

- [x] **AC-9:** "Try again" continues where it stopped: the same `Idempotency-Key`, and only the files that are missing. One claim
      exists afterwards. _(unit)_
- [x] **AC-10:** Refusals of the API are shown in plain words, at the right field or document if one is named. After
      `DOCUMENT_CONTENT_MISMATCH` the website offers a new claim with the fields already filled in. _(unit)_
- [x] **AC-11:** Any other failure shows a message, "Try again", and the trace ID to quote when asking for help. _(unit)_

- [x] **AC-21:** The page of a draft offers "Finish this claim". It names the missing files, accepts only a file with the same name,
      type and size, sends it and submits. _(unit)_
- [x] **AC-22:** Nothing is sent before the summary is confirmed. Until the claim is submitted, the browser warns before the page is
      closed or left. _(unit)_

### Seeing claims

- [x] **AC-12:** The list shows date, provider, type, amount and status of each claim, newest first, and loads 20 more on request.
      Without claims it invites to create the first one. _(unit)_
- [x] **AC-13:** The page of one claim shows all fields, the history and the documents. A document opens in a new tab; its link is
      fetched when it is clicked, not before. _(unit)_
- [x] **AC-14:** An unknown claim and somebody else's claim show the same "not found" page. _(unit)_

### For everybody

- [ ] **AC-15:** Everything works with the keyboard alone. Fields have labels, messages are announced to screen readers, and
      nothing is shown by colour only. _(unit for labels and messages; 045 for the rest)_
- [ ] **AC-16:** The pages work from 360 pixels wide, without scrolling sideways. _(045)_
- [ ] **AC-17:** Sample 01 goes from signing in to the list in a real browser, with the real local system. _(045)_

### Running it

- [x] **AC-18:** The same image runs locally and on Google Cloud; only settings given at start differ. _(unit)_
- [x] **AC-19:** The website tells the browser to load code only from itself, and to talk only to the API, Firebase and storage.
      _(unit)_
- [x] **AC-20:** Types of requests and answers come from `claims-api.v1.yaml`. The gate fails if they are out of date. _(unit)_

## Non-Functional Requirements

- The JavaScript for the first page is under 250 KB compressed.
- No token, claim or file name is written to the console or kept in local storage.
- Own simple look in plain CSS; no component library, no fonts or images from other websites. English only.
- All fast tests of this repository together stay under 10 seconds.

## Out of Scope

- The outcome, its reason, and refreshing the status by itself (022). Until then a claim stays *Submitted*.
- Pages for adjudicators (023) and admins (044). If they sign in, they see their own claims, like everyone.
- Forgotten passwords, changing a password, other languages, dark mode, email messages.

## Open Questions

None. Answered by the user on 2026-12-20:

- **Q1** The claim is saved only after the claimant confirms the summary. Before that everything stays in the browser (AC-22).
- **Q2** A draft left behind can be finished from its page (AC-21).
- **Q3** Somebody stays signed in until the browser tab is closed (AC-23).

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved; Q1 to Q3 answered as proposed. AC-21 to AC-23 added for them.
- 2026-12-20 — Implemented. AC-15, AC-16, AC-17 and AC-23 stay open until 045; each worked once in a real browser. A refused
  draft opened later names the wrong files and links to an empty form; only the page that was just sent keeps the details.
- 2026-12-22 — Changed on the user's request (D-050): only claimants create claims. "New claim" and finishing a draft are offered to claimants only; for staff the address says so.
- 2026-12-22 — Staff no longer see claims of their own as claimants: *My claims* is for claimants only (D-054, 044 AC-34).
