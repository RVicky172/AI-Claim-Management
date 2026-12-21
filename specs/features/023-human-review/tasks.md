# 023 — Human Review · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. In every task the test is written first and must fail before
the code makes it pass. File paths are relative to the service named in the group heading. When a task is done, tick it
and add a **Result (YYYY-MM-DD):** note.

The claims-api group (T020 to T027) and the adjudicator group (T030 to T033) depend only on T010 and can run in parallel.
The web group (T040 to T046) needs T010, and needs claims-api running only for the hand walk in T050.

## Setup — the contract, its own change

- [x] **T010** — Contract additions (plan §1 a to d): `ReviewClaimPage` with `reviewed`; `ReviewClaim.may_decide`;
      `review.previous_reason_codes`; history `by` for everyone, `actor` and `note` described as staff only. All
      optional, nothing removed. Web types generated again · files: `shared/contracts/openapi/claims-api.v1.yaml`,
      `services/web/src/api-types.ts` · test: `services/claims-api/tests/test_openapi.py` (new checks fail before the
      edit; existing claimant schemas unchanged apart from the optional `by`); `services/web/src/contract.test.ts`
      (fails until `npm run api-types`)
      **Result (2026-12-21):** `ReviewClaimPage` (items = `Claim` + `reviewed`), `ReviewClaim.may_decide` (required),
      `review.previous_reason_codes` (required in a review), history `by`, `actor`, `note` (optional). Descriptions now
      say that the caller's own claims are not found in staff views (D-029); `listReviewClaims` lists 422 for a wrong
      cursor. Four new `test_openapi.py` tests failed before the edit; `api-types.ts` generated again.
      `python scripts/check.py`: all 6 green, 3.6 s.

## claims-api (`services/claims-api/`)

- [ ] **T020** — Pure rules: `may_decide`, `on_review`, `history_by`, fixed texts `REVIEWED_SUMMARY` · files:
      `claims_api/rules.py` · test: `tests/test_review_rules.py`: every status × reviewed × role for `may_decide`; every
      status for `on_review`; `system`, own ID and another ID for `history_by`
- [ ] **T021** `[P]` — Pure checks of a decision: `check_feedback` and `check_decision` (plan §5.1) · files:
      `claims_api/rules.py` · test: `tests/test_review_rules.py`: both sides of every limit (note 2 and 3, 500 and 501
      characters; amount 0, 1, claimed, claimed + 1; 0, 1, 10, 11 corrections; *correct* with one correction; a field
      twice; each field with a value of each wrong kind and with null; feedback missing with an AI result, present
      without)
- [ ] **T022** — Table `claim_reviews` with its checks, index `ix_claims_review`, migration 0003 · files:
      `claims_api/database.py`, `migrations/versions/0003_reviews.py` · test: `tests/test_database.py`: PostgreSQL DDL of
      table, checks and index; the migration repeats the same texts; `alembic check` against PostgreSQL in T050
- [ ] **T023** — Access condition `staff_may_see` and own-claim rule in `find_document` (plan §3, P1) · files:
      `claims_api/database.py` · test: `tests/test_review_access.py`: compiled SQL for adjudicator with groups, without
      groups (never "all"), admin; draft excluded; own claim excluded; `find_document` still lets owners open their own
      claim and refuses staff on their own claim
- [ ] **T024** — Staff list and staff claim: queries, `ReviewClaim`, `ReviewClaimPage`, cursor, `reviewed`, unfiltered
      decision, assessment as stored, history with `by`/`actor`/`note`, `may_decide`; two GET routes (plan §4) · files:
      `claims_api/reviews.py`, `claims_api/database.py`, `claims_api/routes.py` · test: `tests/test_reviews.py` with the
      recording `Engine`: order oldest first, 20 a page, cursor round trip, status filter, `reviewed` mark, every reason
      code kept, assessment unchanged, 404 when the access condition finds nothing; `tests/test_auth.py`: table 7.2 for
      both routes (claimant 403, adjudicator and admin allowed); `tests/test_openapi.py`: answers fit the contract
- [ ] **T025** — Deciding: `ReviewDecision`, `decide` in one locked transaction (claim update with empty codes and fixed
      text, `claim_reviews` row with the previous decision, history with the note, `claim.reviewed.v1` in the outbox);
      unique violation → 409; POST route (plan §5) · files: `claims_api/reviews.py`, `claims_api/database.py`,
      `claims_api/routes.py`, `claims_api/errors.py` · test: `tests/test_reviews.py`: statement order in one
      transaction; event body valid against `claim.reviewed.v1.schema.json`, with `ai_feedback: null` when there is no AI
      result; `SUBMITTED` → 409; reviewed → 409; unique violation → 409 with nothing committed; a second request changes
      nothing; 422 names the field; `tests/test_auth.py`: admin and claimant 403
- [ ] **T026** — Claimant view after a review: history `by` on the claimant's claim; no staff field can appear · files:
      `claims_api/claims.py` · test: `tests/test_claim_view.py`: a reviewed claim as the claimant sees it has empty codes
      and the fixed text, and its JSON has no `note`, `actor`, `review`, `assessment`, `previous_*` or reviewer ID
- [ ] **T027** — Logs and the never-changed rule: `review_saved` with claim ID, review ID and outcome only; no `UPDATE` or
      `DELETE` on `claim_reviews` or `claim_history` anywhere in the code · files: `claims_api/reviews.py` · test:
      `tests/test_reviews.py`: a marker note, amount, corrected value and user ID never in the log lines; a source search
      for changes to the two tables

## adjudicator (`services/adjudicator/`)

- [ ] **T030** `[P]` — Form of `claim.reviewed.v1`: `Reviewed`, strict, extra fields ignored, errors with field names
      only · files: `adjudicator/messages.py` · test: `tests/test_messages.py`: valid events (with and without feedback,
      each verdict, each field) and wrong ones, each also judged by the JSON schema, which must agree; a marker value never
      in an error text
- [ ] **T031** — Table `assessment_feedback`, `Database.keep` in one transaction, `accuracy()` query, migration 0002 ·
      files: `adjudicator/database.py`, `migrations/versions/0002_feedback.py` · test: `tests/test_database.py` (new):
      DDL and migration agree; statement order (`processed_events`, look-up, insert `ON CONFLICT DO NOTHING`); no
      statement touches `adjudications` except the look-up; `accuracy()` compiles to the LLD 4.12 join and grouping
- [ ] **T032** — Handler `Feedback.handle`: check, keep, unknown claim → `PermanentError`, repeat → nothing, log
      `feedback_saved` with the verdict only · files: `adjudicator/feedback.py` · test: `tests/test_feedback.py` with a
      fake store: saved, repeated, unknown claim, wrong form, no feedback; log lines have no comment, values or IDs other
      than claim, review and event
- [ ] **T033** — Second consumer `ai-feedback` on `claim.reviewed.v1` in `service.py`; README · files:
      `adjudicator/service.py`, `adjudicator/__main__.py`, `README.md` · test: `tests/test_service.py`: both consumers and
      the relay start, with the right groups, topics and dead-letter topic; one failing stops all

## web (`services/web/src/`)

- [ ] **T040** `[P]` — Role from the token for showing links: `Session.role()`; header link "Review claims" for staff
      only · files: `session.ts`, `App.tsx`, `testing/fakes.ts` · test: `session.test.ts` (claims read from the token,
      unknown or missing → claimant); `App.test.tsx` (link for adjudicator and admin, none for claimant). First check that
      the emulator's token carries the role; if not, use the fallback of the plan's risks
- [ ] **T041** — API calls `listReviewClaims`, `getReviewClaim`, `decideClaim`; base path per call · files: `api.ts` ·
      test: `api.test.ts`: addresses, query, body, 401 retry still works for old and new calls
- [ ] **T042** `[P]` — Pure helpers: `compare` (AI fact against claim field, differences, unknown or missing fields) and
      `checkDecision` (the API's limits) · files: `features/reviews/compare.ts`, `features/reviews/check-decision.ts` ·
      test: `compare.test.ts`, `check-decision.test.ts`, with the same edge values as T021
- [ ] **T043** — Staff list `/reviews`: filter (default *In review*), columns, "Reviewed" mark, "More" with cursor,
      empty list, errors · files: `features/reviews/ReviewList.tsx`, `App.tsx` · test: `review-list.test.tsx`
- [ ] **T044** — Staff page `/reviews/{id}`: claim, documents, history with who and note, all codes, review if any,
      `AiResult` with differences marked in text; AI notes, line items and the note shown as text (a test feeds markup and
      a link) · files: `features/reviews/ReviewPage.tsx`, `features/reviews/AiResult.tsx` · test: `review-page.test.tsx`
- [ ] **T045** — Decision form, shown only when `may_decide`: outcome, amount, note, verdict, corrections with inputs of
      the right kind; 422 at the field; 409 message and reload; success shows the review · files:
      `features/reviews/DecisionForm.tsx` · test: `decision-form.test.tsx`: hidden without `may_decide`; sends the right
      body for approve with corrections and reject without AI result; 409 and 422 paths; keyboard order of the controls
- [ ] **T046** — Claimant page shows "by staff" / "by the system" from history `by` · files:
      `features/claims/ClaimPage.tsx` · test: `outcome.test.tsx`: both labels; never an ID

## Integration

- [ ] **T050** — Whole path once by hand (plan §9): `docker compose up --build --wait`, `alembic check` in both databases,
      a scratchpad script walks docs/07 7.7 with the five local users and checks every status code, the claimant's view,
      the admin's 403, one `assessment_feedback` row and an unchanged `adjudications` row; the staff pages clicked through
      once in a browser; logs of claims-api, claims-worker and adjudicator searched for the note, comment and values ·
      test: manual, numbers in the Result
- [ ] **T051** — Add 023's slow tests to the 045 list in `specs/roadmap.md`: two decisions at once and all-or-nothing in
      PostgreSQL (AC-14, AC-16); accuracy counts (AC-23); the 7.7 path as a repeatable end-to-end test (AC-24); Kafka and
      adjudication database outages (AC-25); keyboard and 360 pixels on the new pages

## Verify

- [ ] **T090** — Docs: `docs/04-lld.md` 4.4 and 4.12 (tables, index, consumer), `docs/07-users-and-access.md` 7.2 (own
      claims stay out of staff views), service READMEs, `specs/architecture.md`.
- [ ] **T091** — Every Definition-of-Done gate green (`python scripts/check.py`, `docker compose build`); record the
      numbers.
- [ ] **T092** — Tick proven ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`,
      `specs/memory/MEMORY.md`.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T024, T040 |
| AC-2 | T023, T024 |
| AC-3 | T023, T024 |
| AC-4 | T025 |
| AC-5 | T023, T024, T025 |
| AC-6 | T024, T025 |
| AC-7 | T024, T043 |
| AC-8 | T024, T043 |
| AC-9 | T010, T024, T043 |
| AC-10 | T010, T024, T044 |
| AC-11 | T042, T044 |
| AC-12 | T044 |
| AC-13 | T020, T021, T025, T042, T045 |
| AC-14 | T020, T025, T045; 045 (T051) |
| AC-15 | T021, T025, T042, T045 |
| AC-16 | T022, T025; 045 (T051) |
| AC-17 | T022, T027 |
| AC-18 | T025 |
| AC-19 | T020, T026 |
| AC-20 | T010, T020, T026, T046 |
| AC-21 | T030, T031, T032 |
| AC-22 | T031, T032 |
| AC-23 | T031; 045 (T051) |
| AC-24 | T050; 045 (T051) |
| AC-25 | 045 (T051) |
| AC-26 | T027, T032, T050 |
