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

- [x] **T020** — Pure rules: `may_decide`, `on_review`, `history_by`, fixed texts `REVIEWED_SUMMARY` · files:
      `claims_api/rules.py` · test: `tests/test_review_rules.py`: every status × reviewed × role for `may_decide`; every
      status for `on_review`; `system`, own ID and another ID for `history_by`
      **Result (2026-12-21):** `OnReview`, `on_review`, `may_decide` (takes "has review:decide" as a flag, so
      `rules.py` still imports nothing of ours), `history_by`, `REVIEWED_SUMMARY`. 39 tests: every status ×
      reviewed × permission. `python scripts/check.py claims-api` green, 3.0 s.
- [x] **T021** `[P]` — Pure checks of a decision: `check_feedback` and `check_decision` (plan §5.1) · files:
      `claims_api/rules.py` · test: `tests/test_review_rules.py`: both sides of every limit (note 2 and 3, 500 and 501
      characters; amount 0, 1, claimed, claimed + 1; 0, 1, 10, 11 corrections; *correct* with one correction; a field
      twice; each field with a value of each wrong kind and with null; feedback missing with an AI result, present
      without)
      **Result (2026-12-21):** `Verdict`, `CORRECTABLE` (kind and "null allowed" per field), `check_feedback`,
      `check_decision`. 43 tests, both sides of every limit. Only six fields exist, so with "each field once" more
      than six corrections always fail; the 1-to-10 count is still checked first. The note limits (3 to 500) are
      in `NOTE` and tested with the request model in T025. Caught when broken: `True` taken as cents, a repeated
      field let through. claims-api green, 3.0 s.
- [x] **T022** — Table `claim_reviews` with its checks, index `ix_claims_review`, migration 0003 · files:
      `claims_api/database.py`, `migrations/versions/0003_reviews.py` · test: `tests/test_database.py`: PostgreSQL DDL of
      table, checks and index; the migration repeats the same texts; `alembic check` against PostgreSQL in T050
      **Result (2026-12-21):** Table `claim_reviews` (unique `claim_id`, foreign key, four checks: outcome,
      previous outcome, amount > 0 exactly for approval, feedback an object or null), index `ix_claims_review`
      (status, submitted_at, id), migration 0003 written by hand. 3 tests on the PostgreSQL DDL and on the
      migration, compared without spaces so the formatter does not matter. `alembic check` waits for T050. claims-
      api green, 3.0 s.
- [x] **T023** — Access condition `staff_may_see` and own-claim rule in `find_document` (plan §3, P1) · files:
      `claims_api/database.py` · test: `tests/test_review_access.py`: compiled SQL for adjudicator with groups, without
      groups (never "all"), admin; draft excluded; own claim excluded; `find_document` still lets owners open their own
      claim and refuses staff on their own claim
      **Result (2026-12-21):** `database.staff_may_see(user_id, reviews)`: not a draft, type in the groups, not
      the caller's own claim. `find_document` uses it beside "owner", so owners still open their own documents,
      and staff never open them through the staff path. No groups compiles to `1 != 1`, never to "all". 5 tests on
      the compiled SQL; dropping the own-claim part was caught (3 tests). claims-api green, 3.2 s.
- [x] **T024** — Staff list and staff claim: queries, `ReviewClaim`, `ReviewClaimPage`, cursor, `reviewed`, unfiltered
      decision, assessment as stored, history with `by`/`actor`/`note`, `may_decide`; two GET routes (plan §4) · files:
      `claims_api/reviews.py`, `claims_api/database.py`, `claims_api/routes.py` · test: `tests/test_reviews.py` with the
      recording `Engine`: order oldest first, 20 a page, cursor round trip, status filter, `reviewed` mark, every reason
      code kept, assessment unchanged, 404 when the access condition finds nothing; `tests/test_auth.py`: table 7.2 for
      both routes (claimant 403, adjudicator and admin allowed); `tests/test_openapi.py`: answers fit the contract
      **Result (2026-12-21):** `reviews.py`: `ReviewClaim`, `ReviewClaimItem` (a `Claim` with `reviewed`),
      `ReviewClaimPage`, `list_for_staff`, `read_for_staff`; in `database.py` `list_for_staff`, `find_for_staff`
      (optional row lock on `claims` only), `find_review`; two GET routes with `review:read`. `claims.py` shares
      `claim_fields`, `claimant_history`, `decision_for_staff` and the cursor (now `make_cursor`/`read_cursor`);
      history gained `by` here already (tested in T026). 11 tests in `test_reviews.py`, every answer validated
      against the contract with `jsonschema`: it caught `description: null`, which the contract does not allow
      (now left out). 8 route tests in `test_auth.py`. The old check "no `assessment` anywhere in the OpenAPI
      document" now walks only what claimant endpoints can return, and looks for 7 staff-only names. Dropping the
      access condition was caught (3 tests). claims-api green, 3.2 s.
- [x] **T025** — Deciding: `ReviewDecision`, `decide` in one locked transaction (claim update with empty codes and fixed
      text, `claim_reviews` row with the previous decision, history with the note, `claim.reviewed.v1` in the outbox);
      unique violation → 409; POST route (plan §5) · files: `claims_api/reviews.py`, `claims_api/database.py`,
      `claims_api/routes.py`, `claims_api/errors.py` · test: `tests/test_reviews.py`: statement order in one
      transaction; event body valid against `claim.reviewed.v1.schema.json`, with `ai_feedback: null` when there is no AI
      result; `SUBMITTED` → 409; reviewed → 409; unique violation → 409 with nothing committed; a second request changes
      nothing; 422 names the field; `tests/test_auth.py`: admin and claimant 403
      **Result (2026-12-21):** `ReviewDecision` (strict, unknown fields refused, note 3 to 500 characters after
      trimming, printable), `AiFeedback`, `Correction`; `reviews.decide`: one transaction with the claim row
      locked (`FOR UPDATE OF claims`), `on_review`, `check_decision`, then `save_review` (UPDATE only from the
      status seen, INSERT `claim_reviews`), history with note, `claim.reviewed.v1` in the outbox, the staff view
      as answer. IntegrityError → 409 `ALREADY_REVIEWED`; a claim without outcome → 409 `CLAIM_NOT_DECIDED`. The
      event has no note. `add_history` takes an optional note. 32 new tests (43 in `test_reviews.py`): statement
      order, the event against its JSON schema, every 409 and 422, the request model; POST route with
      `review:decide` in `test_auth.py` (admin and claimant 403). Caught when broken: unique violation ignored,
      codes kept for the claimant. One run hit a Windows socket-buffer error (WinError 10055) outside these tests;
      the repeat was green. claims-api green, 3.2 s.
- [x] **T026** — Claimant view after a review: history `by` on the claimant's claim; no staff field can appear · files:
      `claims_api/claims.py` · test: `tests/test_claim_view.py`: a reviewed claim as the claimant sees it has empty codes
      and the fixed text, and its JSON has no `note`, `actor`, `review`, `assessment`, `previous_*` or reviewer ID
      **Result (2026-12-21):** History `by` was already built in T024 (`claimant_history`). 2 new tests in
      `test_claim_view.py`: a reviewed claim shows empty codes, the fixed text, `ADJUDICATOR` and the amount,
      without `review_id` or any of the 7 staff-only names; history says `CLAIMANT`, `SYSTEM`, `STAFF`, never the
      ID or the note. Passed at once; `history_by` broken to always say `CLAIMANT` was caught. claims-api green,
      3.3 s.
- [x] **T027** — Logs and the never-changed rule: `review_saved` with claim ID, review ID and outcome only; no `UPDATE` or
      `DELETE` on `claim_reviews` or `claim_history` anywhere in the code · files: `claims_api/reviews.py` · test:
      `tests/test_reviews.py`: a marker note, amount, corrected value and user ID never in the log lines; a source search
      for changes to the two tables
      **Result (2026-12-21):** `review_saved` holds `claim_id`, `review_id`, `outcome` (trace ID from the request,
      as for every line). Test: a marker in note, comment and corrected value, an odd amount, the adjudicator's
      and the claimant's IDs and the provider are in no part of the line; the note added to the line was caught. A
      source search finds no `update(`/`delete(` and no raw `UPDATE`/`DELETE FROM` for `claim_reviews` or
      `claim_history`. 45 tests in `test_reviews.py`. claims-api green, 3.5 s.

## adjudicator (`services/adjudicator/`)

- [x] **T030** `[P]` — Form of `claim.reviewed.v1`: `Reviewed`, strict, extra fields ignored, errors with field names
      only · files: `adjudicator/messages.py` · test: `tests/test_messages.py`: valid events (with and without feedback,
      each verdict, each field) and wrong ones, each also judged by the JSON schema, which must agree; a marker value never
      in an error text
      **Result (2026-12-21):** `Reviewed`, `AiFeedback`, `Correction` (strict, extra fields ignored, errors with
      field names only, texts PostgreSQL cannot store refused); `REVIEWED` topic name; `feedback()` gives the
      feedback as sent. 47 tests: 16 valid and 31 wrong events, each also judged by the JSON schema, which agrees
      every time. Found here: `model_dump(exclude_none=True)` also dropped `correct_value: null` inside
      corrections; the same code in claims-api (T025) would have answered 500. Fixed in both, with a test in each
      (learnings). Full gate green, 3.8 s.
- [x] **T031** — Table `assessment_feedback`, `Database.keep` in one transaction, `accuracy()` query, migration 0002 ·
      files: `adjudicator/database.py`, `migrations/versions/0002_feedback.py` · test: `tests/test_database.py` (new):
      DDL and migration agree; statement order (`processed_events`, look-up, insert `ON CONFLICT DO NOTHING`); no
      statement touches `adjudications` except the look-up; `accuracy()` compiles to the LLD 4.12 join and grouping
      **Result (2026-12-21):** Table `assessment_feedback` (primary key `review_id`, unique `claim_id` with a
      foreign key to `adjudications.claim_id`, checks on verdict and "verdict and corrections together"),
      `Database.keep` (`first_time` for group `ai-feedback`, look-up, INSERT `ON CONFLICT (claim_id) DO NOTHING`),
      `accuracy()` (the 4.12 join, judged reviews only), migration 0002 by hand. `Kept` and `Store` live in the
      new `feedback.py`. 7 tests with a small recording engine of its own (services share no code);
      `postgresql.dialect()` is an untyped call for this service's stricter mypy, so it is made once with one
      ignore. Dropping the unknown-claim check was caught. adjudicator green, 3.1 s.
- [x] **T032** — Handler `Feedback.handle`: check, keep, unknown claim → `PermanentError`, repeat → nothing, log
      `feedback_saved` with the verdict only · files: `adjudicator/feedback.py` · test: `tests/test_feedback.py` with a
      fake store: saved, repeated, unknown claim, wrong form, no feedback; log lines have no comment, values or IDs other
      than claim, review and event
      **Result (2026-12-21):** `feedback.py`: `Feedback.handle` checks the event type and form, keeps through the
      store, logs `feedback_saved` with `verdict` only (claim and review ID as log fields) or
      `event_already_processed`. Written with T031; 5 tests in `test_feedback.py` with a store in memory passed at
      once. Caught when broken: the feedback added to the log line (1 test), repeats not noticed (3). adjudicator
      green, 2.4 s.
- [x] **T033** — Second consumer `ai-feedback` on `claim.reviewed.v1` in `service.py`; README · files:
      `adjudicator/service.py`, `adjudicator/__main__.py`, `README.md` · test: `tests/test_service.py`: both consumers and
      the relay start, with the right groups, topics and dead-letter topic; one failing stops all
      **Result (2026-12-21):** `service.run` takes a second handler and starts `EventConsumer` with group `ai-
      feedback` on `claim.reviewed.v1` (same dead-letter topic) beside the first consumer and the relay; all three
      share the pool of 2. `__main__` gives it `Feedback(Database(engine)).handle`. `test_service.py`: both
      consumers with their groups, topics, handlers and dead-letter topic, one relay, ready only while running; a
      failing part still ends all (3 tests failed before the change). README: consumers, modules, accuracy query.
      Full gate green.

## web (`services/web/src/`)

- [x] **T040** `[P]` — Role from the token for showing links: `Session.role()`; header link "Review claims" for staff
      only · files: `session.ts`, `App.tsx`, `testing/fakes.ts` · test: `session.test.ts` (claims read from the token,
      unknown or missing → claimant); `App.test.tsx` (link for adjudicator and admin, none for claimant). First check that
      the emulator's token carries the role; if not, use the fallback of the plan's risks
      **Result (2026-12-21):** `Session.role()` reads `role` from `getIdTokenResult().claims`; only `adjudicator`
      and `admin` count, anything else (missing, unknown, a list, nobody signed in) is `claimant`. The header
      shows "Review claims" for staff, in a `nav` named "Staff"; the role is asked again for each new user, and a
      failure leaves the link hidden. The local users carry their roles as custom claims, which claims-api already
      reads from emulator tokens, so the fallback of the plan is not needed. 7 session tests, 3 app tests; the
      link shown to everyone was caught. web green, 4.2 s.
- [x] **T041** — API calls `listReviewClaims`, `getReviewClaim`, `decideClaim`; base path per call · files: `api.ts` ·
      test: `api.test.ts`: addresses, query, body, 401 retry still works for old and new calls
      **Result (2026-12-21):** `listReviewClaims(status, cursor)`, `getReviewClaim`, `decideClaim` (JSON body);
      the base path is now `/v1` and each call names its own path. Types `ReviewClaim`, `ReviewClaimPage`,
      `ReviewDecision`, `AiFeedback`, `StaffStatus`; `assessment` is typed `Record<string, unknown> | null`,
      because the contract leaves it open and generated types made it `Record<string, never>`. Fakes for the staff
      calls and a `reviewClaim()` sample. 2 new tests (addresses with encoded IDs, query, method, body; 401
      renewal on staff calls) failed before; old address tests still pass. web green.
- [x] **T042** `[P]` — Pure helpers: `compare` (AI fact against claim field, differences, unknown or missing fields) and
      `checkDecision` (the API's limits) · files: `features/reviews/compare.ts`, `features/reviews/check-decision.ts` ·
      test: `compare.test.ts`, `check-decision.test.ts`, with the same edge values as T021
      **Result (2026-12-21):** `compare.ts`: `compare` (provider, date, amount, currency side by side; names
      compared without case and extra spaces; a missing or odd value is "Not found" and counts as a difference),
      `readFacts` (every other fact read with care: a wrong kind becomes unknown, texts stay texts), `isDay`.
      `check-decision.ts`: `toDecision` turns the form's texts into the request body with the API's limits and the
      API's field names (so a 422 lands at the same place), `FIELDS` (kind and reading per correctable field),
      `toCents`. 12 tests, the same edge values as T021. Caught when broken: an amount difference not marked, an
      amount above the claim let through (3 tests failed). web green, 4.2 s.
- [x] **T043** — Staff list `/reviews`: filter (default *In review*), columns, "Reviewed" mark, "More" with cursor,
      empty list, errors · files: `features/reviews/ReviewList.tsx`, `App.tsx` · test: `review-list.test.tsx`
      **Result (2026-12-21):** `ReviewList.tsx` at `/reviews`: filter "Show" (In review first, then Submitted,
      Approved, Rejected, All), provider as link to `/reviews/{id}`, amount, type, service date, submitted time,
      status, "Reviewed by a person"; "Show more" with the cursor; errors with "Try again"; "No claims here." when
      empty; a 403 shows the API's refusal. `problems.ts` knows `CLAIM_NOT_DECIDED` and `ALREADY_REVIEWED`. 5
      tests; the mark removed was caught. web green, 4.4 s.
- [x] **T044** — Staff page `/reviews/{id}`: claim, documents, history with who and note, all codes, review if any,
      `AiResult` with differences marked in text; AI notes, line items and the note shown as text (a test feeds markup and
      a link) · files: `features/reviews/ReviewPage.tsx`, `features/reviews/AiResult.tsx` · test: `review-page.test.tsx`
      **Result (2026-12-21):** `ReviewPage.tsx` at `/reviews/{id}`: claim fields, outcome with every reason code
      ("Automatic outcome" or "Outcome" by a person), the review (who, when, before with its codes, note, verdict,
      corrections shown by kind, comment), the AI result, documents (the claimant page's `Documents`, now
      exported), history with "by the claimant / the system / staff-ID" and notes; 404 shows "Not found".
      `AiResult.tsx`: a table "What the AI read" with "Same"/"Differs" in words (colour only adds to it), then
      valid invoice, suspicion, confidence, model, invoice lines and notes, all as text. A few styles; notes keep
      their line breaks. 7 tests: one feeds an image tag and a link through notes and line items and finds neither
      in the page; another fails if any page uses `dangerouslySetInnerHTML`, which was caught when tried. web
      green, 4.5 s.
- [x] **T045** — Decision form, shown only when `may_decide`: outcome, amount, note, verdict, corrections with inputs of
      the right kind; 422 at the field; 409 message and reload; success shows the review · files:
      `features/reviews/DecisionForm.tsx` · test: `decision-form.test.tsx`: hidden without `may_decide`; sends the right
      body for approve with corrections and reject without AI result; 409 and 422 paths; keyboard order of the controls
      **Result (2026-12-21):** `DecisionForm.tsx`, shown only when `may_decide`: outcome (radios), amount for an
      approval, note, and with an AI result the verdict, rows of field + right value (a yes/no list, a date or a
      text box by the field's kind; empty means none), "Add a correction" (at most one row per field), a comment.
      Mistakes found before sending, or named by a 422, are shown at their field (element IDs are the API's field
      names with dots as dashes) and the focus moves to the first. 409 `ALREADY_REVIEWED`: the page announces
      "Someone else has just reviewed this claim." and loads the claim again, which hides the form. 7 tests, one
      of them for the order of all 13 controls. Caught when broken: form shown without `may_decide` (3 tests), 422
      not mapped to fields (1). web green, 5.8 s; the whole gate stays under 10 s because projects run in
      parallel.
- [x] **T046** — Claimant page shows "by staff" / "by the system" from history `by` · files:
      `features/claims/ClaimPage.tsx` · test: `outcome.test.tsx`: both labels; never an ID
      **Result (2026-12-21):** The claimant's history ends each step with "by you", "by the system" or "by staff",
      from `by`; nothing else of the change is shown. 1 test in `outcome.test.tsx` (it needs the file's fake-timer
      wait: `findByText` never resolves under fake timers and timed out after 5 s). A person's ID in place of
      "staff" was caught. web green, 5.9 s.

## Integration

- [x] **T050** — Whole path once by hand (plan §9): `docker compose up --build --wait`, `alembic check` in both databases,
      a scratchpad script walks docs/07 7.7 with the five local users and checks every status code, the claimant's view,
      the admin's 403, one `assessment_feedback` row and an unchanged `adjudications` row; the staff pages clicked through
      once in a browser; logs of claims-api, claims-worker and adjudicator searched for the note, comment and values ·
      test: manual, numbers in the Result
      **Result (2026-12-21):** System rebuilt with `docker compose up --build --wait`; `alembic current` is 0003
      (claims) and 0002 (adjudication), `alembic check` finds no difference in either. A scratchpad script walked
      docs/07 7.7 through claims-api with the five local users: 28 of 28 checks passed. Sample 05 was in review
      after 2.3 s; claimant2 got 404; the dental adjudicator got 404 on the claim and its document and saw no
      medical claim; the adjudicator saw it in the list with the AI result and its code, got 422 at the amount for
      $2,500.01, then approved $2,400.00 with one correction, and got 409 `ALREADY_REVIEWED` the second time. The
      claimant saw APPROVED, $2,400.00, no codes, the fixed text and "by STAFF", with no AI report, note, comment
      or reviewer ID anywhere in the answer. The admin saw `local-adjudicator` as reviewer, `may_decide` false,
      and got 403 on deciding. AC-5: the adjudicator's own claim (sample 01) gave 404 on the staff page and the
      decision, stayed readable as theirs, and the dental adjudicator could see it. Databases: one `claim_reviews`
      row; history by `local-adjudicator` with the note; `claim.reviewed.v1` sent; one `assessment_feedback` row
      (PARTLY_CORRECT, the correction, the comment) beside an unchanged adjudication (still NEEDS_REVIEW with its
      AI result). `feedback_saved` came 130 ms after `review_saved`, with the same trace ID. The note and comment
      markers are in no log line of claims-api, claims-worker or adjudicator. **Not done:** the click-through in a
      browser. The Chrome extension was not connected; the site answers 200 on `/reviews` and `/reviews/{id}` and
      serves the new pages, but nobody has looked at them in a browser yet. It is on the 045 list (T051).
- [x] **T051** — Add 023's slow tests to the 045 list in `specs/roadmap.md`: two decisions at once and all-or-nothing in
      PostgreSQL (AC-14, AC-16); accuracy counts (AC-23); the 7.7 path as a repeatable end-to-end test (AC-24); Kafka and
      adjudication database outages (AC-25); keyboard and 360 pixels on the new pages
      **Result (2026-12-21):** Added to the 045 list in `roadmap.md`: two decisions at once and all-or-nothing in
      PostgreSQL (AC-14, AC-16), the accuracy counts (AC-23), the 7.7 path as a repeatable end-to-end test
      including the browser part T050 could not do (AC-24), Kafka and adjudication database outages (AC-25),
      keyboard and 360 pixels on the three new screens.

## Verify

- [x] **T090** — Docs: `docs/gcp/03-low-level-design.md` 4.4 and 4.12 (tables, index, consumer), `docs/system/03-users-and-access.md` 7.2 (own
      claims stay out of staff views), service READMEs, `specs/architecture.md`.
      **Result (2026-12-21):** docs/gcp/03-low-level-design.md (endpoint table: 404 for own claims, staff-view rule, claim_reviews
      and ix_claims_review, the ai-feedback consumer), docs/07 7.2, both service READMEs and specs/architecture.md
      (claim.reviewed.v1 row, what 023 established).
- [x] **T091** — Every Definition-of-Done gate green (`python scripts/check.py`, `docker compose build`); record the
      numbers.
      **Result (2026-12-21):** python scripts/check.py green, 6.1 s (claims-api 390 fast tests, adjudicator 221,
      web 106); docker compose build green in 4 s.
- [x] **T092** — Tick proven ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`,
      `specs/memory/MEMORY.md`.
      **Result (2026-12-21):** 21 of 26 ACs ticked, Status Implemented; AC-14, AC-16, AC-23, AC-24 proven in part,
      AC-25 waits for 045. Roadmap 023 done, progress.md and MEMORY.md updated.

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
