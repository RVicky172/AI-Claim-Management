# 023 — Human Review · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

Four changes, in this order, as the service boundaries require (Q7, D-028):

1. the contract (§1), its own change;
2. claims-api: tables, staff endpoints, the decision (§2 to §6);
3. the adjudicator service: the feedback consumer (§7);
4. the website: staff list and review page (§8).

2 and 3 depend only on the contract and can be built in parallel. The walk through all roles by hand (§9) comes last.

Points **(P1)** to **(P4)** were accepted as recommended on 2026-12-21 (D-029). They are listed at the end.

**§1 Contract first, its own change.** Backward-compatible additions to `claims-api.v1.yaml`. Nothing is removed or
renamed, and claimant responses only get an optional field:

- **a. Staff list items** (Q4a). `listReviewClaims` returns `ReviewClaimPage`, whose items are `Claim` plus
  `reviewed: boolean`. The endpoint has no implementation yet, so no client breaks.
- **b. `ReviewClaim.may_decide: boolean`** (Q4b): true only for an adjudicator, on a claim that is not `SUBMITTED` and
  has no review yet. Own claims never reach a staff view at all (P1).
- **c. `ReviewClaim.review.previous_reason_codes`** (array of text): the rules' codes before the review, all of them, so
  that staff keep seeing `SUSPICIOUS_CONTENT` after a review (Q2, AC-10). **(P2)**
- **d. History entries** get `by` (`CLAIMANT`, `SYSTEM`, `STAFF`) in every view, for AC-20, and `actor` (user ID) and
  `note` in staff views only, for AC-10. Both are optional in the schema. **(P2)**

`claim.reviewed.v1` does not change. `web/src/api-types.ts` is generated again (`npm run api-types`). Contract tests in
claims-api and web check the additions.

**§2 Table and index, migration 0003.**
- `claim_reviews`: `id` (UUID, the `review_id`), `claim_id` (unique, foreign key), `adjudicator_id`,
  `previous_outcome`, `previous_decision` (JSONB: the rules' decision as it was, every code included), `outcome`,
  `approved_amount_cents`, `note`, `ai_feedback` (JSONB or null), `reviewed_at`. Checks: outcome `APPROVED` or
  `REJECTED`; amount > 0 exactly when `APPROVED`, else 0; `previous_outcome` one of the three outcomes.
  Rows are only ever inserted (AC-17). The unique `claim_id` is the last guard for "one review per claim" (AC-14).
- `ix_claims_review` on `claims (status, submitted_at, id)`, for the staff list.

**§3 Access, in the queries (AC-1 to AC-6).** `routes.py` gets three routes:

| Route | Permission | Who passes |
| --- | --- | --- |
| `GET /v1/reviews/claims` | `review:read` | adjudicator, admin |
| `GET /v1/reviews/claims/{id}` | `review:read` | adjudicator, admin |
| `POST /v1/reviews/claims/{id}/decision` | `review:decide` | adjudicator |

The existing permission table already says this; the tests over all routes (AN-1) cover the new ones by themselves.
Which claims: one SQL condition, `database.staff_may_see(caller)`:
`status <> 'DRAFT' AND claim_type IN (:caller.reviews) AND claimant_id <> :caller.user_id` **(P1)**. Every staff query
uses it, so a claim outside it is 404 everywhere (AC-2, AC-3). An adjudicator without groups has `reviews = {}`, and
`IN ()` is false: an empty list.

**§4 Staff list and staff claim (AC-7 to AC-12).**
- **List.** `claims.list_for_staff(caller, status, limit, cursor)`: oldest `submitted_at` first, then `id`; 20 a page.
  The cursor holds the last `submitted_at` and `id`, like the claimant's list, so new claims do not move later pages.
  `reviewed` comes from a `LEFT JOIN claim_reviews`. Status filter optional; the web sends `NEEDS_REVIEW` first.
- **One claim.** `claims.read_for_staff(caller, id)` returns `ReviewClaim`:
  - the claim with the stored decision **unfiltered** (every code);
  - `assessment` exactly as stored;
  - `review` with `previous_outcome`, `previous_reason_codes`, `note`, `ai_feedback`, `reviewed_at`, or null;
  - `may_decide` from `rules.may_decide(role, status, reviewed)` (pure);
  - history with `by`, `actor` and `note`.
- `Claim` and `ReviewClaim` stay separate Pydantic models. The claimant's has no field for any of these, so no claimant
  endpoint can return them (AC-19), as in 022.
- Documents: the existing download endpoint already allows staff on submitted claims of their groups. It gets the same
  own-claim rule as §3, so that it agrees with the staff pages (P1).

**§5 Deciding (AC-13 to AC-18).**
1. **Check the request.** `ReviewDecision` (strict Pydantic, `extra="forbid"`):
   - `outcome` `APPROVED` or `REJECTED`;
   - `note` 3 to 500 characters, no control characters;
   - `approved_amount_cents` required for `APPROVED`, left out for `REJECTED`;
   - `ai_feedback` with `verdict`, `corrections` and `comment` up to 500 characters.

   The pure `rules.check_feedback(verdict, corrections)` checks the rest:
   - *correct* has no corrections; *partly correct* and *incorrect* have 1 to 10;
   - each field appears at most once;
   - each value has the right kind:
     - `has_valid_invoice` and `suspicious_content`: true or false;
     - `provider_name`: text of 2 to 120 characters, or null;
     - `service_date`: `YYYY-MM-DD`, or null;
     - `invoice_total_cents`: a whole number ≥ 0, or null;
     - `currency`: three capital letters, or null.

   Wrong input is 422 with the field's place, as in 010 (AC-15).
2. **One transaction** (`claims.decide`):
   - `SELECT … FROM claims WHERE id = … AND <staff_may_see> FOR UPDATE`. No row: 404.
   - `rules.on_review(status, reviewed, has_assessment, request)` (pure) answers one of:

     | Situation | Answer |
     | --- | --- |
     | `SUBMITTED` | 409 `CLAIM_NOT_DECIDED` |
     | reviewed already | 409 `ALREADY_REVIEWED` |
     | AI result and no feedback, or no AI result and feedback | 422 on `ai_feedback` (Q3) |
     | approval above the claimed amount | 422 on `approved_amount_cents` |
     | otherwise | save |

   - Save, all in this transaction (AC-16):
     - `UPDATE claims SET status, decision` with `reason_codes: []`, the fixed text of AC-19, `decided_by: ADJUDICATOR`,
       `decided_at`, `review_id`;
     - insert into `claim_reviews`, with the old decision as `previous_decision`;
     - insert into `claim_history` with the adjudicator's ID and the note;
     - `add_event(claim.reviewed.v1)` to the outbox, with `ai_feedback: null` when there was no AI result.
   - A unique violation on `claim_reviews.claim_id` (two at once, AC-14) becomes 409 `ALREADY_REVIEWED`.
3. Answer: the `ReviewClaim` as it is now.

The row lock also keeps a late `claim.adjudicated.v1` out: 022 only changes `SUBMITTED` claims. `decided_at` and
`reviewed_at` are the same server time, given as an input so that tests set it.

**§6 What the claimant sees (AC-19, AC-20).** The stored decision after a review already has an empty code list and the
fixed text, so `decision_for_claimant` needs no new branch. The fixed texts live in `rules.py`:
"A person checked your claim and approved it." / "A person checked your claim and rejected it."
History `by` comes from the stored `actor`: `system` → `SYSTEM`, the claimant's own ID → `CLAIMANT`, anything else →
`STAFF`. No ID reaches the claimant.

**§7 Adjudicator service: the feedback consumer (AC-21 to AC-23).**
- **Table** `assessment_feedback`, migration 0002:
  - `claim_id`: unique, foreign key to `adjudications.claim_id`;
  - `review_id`, `adjudicator_id`, `previous_outcome`, `outcome`, `reviewed_at`, `received_at`;
  - `verdict`: null when no feedback;
  - `corrections` (JSONB), `comment`.

  `adjudications` is not touched.
- **Handler** `feedback.py`: `Feedback(store).handle(event)`.
  - **Check.** `messages.Reviewed` (strict, extra fields ignored, like `Claim`) checks the event; a mismatch is
    `PermanentError` with field names only.
  - **Save.** `store.keep(reviewed)` runs one transaction:
    - `first_time(connection, "ai-feedback", event)`;
    - look up the adjudication; none → `PermanentError` (AC-22);
    - insert with `ON CONFLICT (claim_id) DO NOTHING`.
  - **Log.** `feedback_saved` with the verdict.
- `service.py` starts a second `EventConsumer` with group `ai-feedback`, topic `claim.reviewed.v1`, same dead-letter
  topic, beside the existing consumer and relay. The topic already exists locally (`infra/local/create-topics.sh`).
- The accuracy query of LLD 4.12 becomes `database.accuracy()` (a SQLAlchemy select), so that a test can check that it is
  built from the real tables. The counts against a known set of reviews are proven in PostgreSQL in 045. **(P3)**

**§8 Website.**
- **Who is staff.** `session.ts` gets `role(): Promise<"claimant" | "adjudicator" | "admin">` from the token's claims
  (`getIdTokenResult`). It is only for showing links; the API decides (7.3).
- **API.** `api.ts` gets `listReviewClaims(status, cursor)`, `getReviewClaim(id)` and `decideClaim(id, decision)`. The
  base path moves from `/v1/claims` into each call.
- **Addresses.** `/reviews` (list) and `/reviews/{id}` (page). The header shows "Review claims" for staff.
- **New files in `features/reviews/`:**
  - `ReviewList.tsx`: status filter (default *In review*), the columns of AC-7, the "Reviewed" mark, and "More" with
    the cursor.
  - `ReviewPage.tsx`: the claim, documents (existing download), history with who and note, all reason codes, the
    review if any.
  - `AiResult.tsx`: each fact next to the claimant's value, with differences marked by text and not by colour alone
    (AC-11). Notes and line items as plain text in React; no `dangerouslySetInnerHTML` anywhere (AC-12; a test feeds
    markup and a link).
  - `DecisionForm.tsx`, shown only when `may_decide`:
    - outcome, amount (approval only), note;
    - verdict, then one row per corrected field, with a field picker and a value input of the right kind;
    - errors from 422 shown at their field;
    - 409 shows "Someone else has just reviewed this claim" and reloads.
  - `compare.ts` (pure): AI fact against claim field.
  - `check-decision.ts` (pure): the same limits as the API, so that mistakes show before sending.
- The claimant's page shows "by staff" or "by the system" from the history's `by` (AC-20). The claim page needs no other
  change.

**§9 The whole path, once by hand (AC-24).** With `docker compose up --build --wait`, a script in the scratchpad walks
docs/07 7.7 through claims-api with the five local users and their tokens from the auth emulator. It checks:
- every status code;
- the claimant's view after approval: no codes, no note, no review;
- the admin's 403 on deciding;
- one row in `assessment_feedback`, and that the `adjudications` row is unchanged.

The page is clicked through once in a browser. The repeatable test goes on the 045 list.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | §1, own change, first |
| `services/web/src/api-types.ts` | regenerate | §1 |
| `services/claims-api/claims_api/rules.py` | modify | `may_decide`, `on_review`, `check_feedback`, fixed texts, `history_by` |
| `services/claims-api/claims_api/reviews.py` | new | `ReviewDecision`, `ReviewClaim`, `list_for_staff`, `read_for_staff`, `decide` |
| `services/claims-api/claims_api/database.py` | modify | `claim_reviews`, `ix_claims_review`, `staff_may_see`, staff queries, own-claim rule in `find_document` |
| `services/claims-api/claims_api/claims.py` | modify | History `by` for the claimant |
| `services/claims-api/claims_api/routes.py` | modify | Three routes |
| `services/claims-api/migrations/versions/0003_reviews.py` | new | §2 |
| `services/claims-api/tests/test_reviews.py`, `test_review_rules.py`, `test_review_access.py` | new | Small tests |
| `services/claims-api/tests/test_database.py`, `test_claim_view.py`, `test_openapi.py` | modify | Small tests |
| `services/adjudicator/adjudicator/feedback.py` | new | §7 handler |
| `services/adjudicator/adjudicator/messages.py` | modify | `Reviewed` |
| `services/adjudicator/adjudicator/database.py` | modify | `assessment_feedback`, `keep`, `accuracy` |
| `services/adjudicator/adjudicator/service.py` | modify | Second consumer |
| `services/adjudicator/migrations/versions/0002_feedback.py` | new | §7 |
| `services/adjudicator/tests/test_feedback.py` | new | Small tests |
| `services/web/src/session.ts`, `api.ts`, `App.tsx` | modify | §8 |
| `services/web/src/features/reviews/*` | new | §8 |
| `services/web/src/features/claims/ClaimPage.tsx` | modify | "by staff" |
| `services/web/src/testing/fakes.ts` | modify | Fake staff API and role |
| `services/claims-api/README.md`, `services/adjudicator/README.md`, `services/web/README.md` | modify | Endpoints, consumer, pages |
| `docs/gcp/03-low-level-design.md` (4.4, 4.12), `docs/system/03-users-and-access.md` (7.2), `specs/architecture.md` | modify | Tables, own-claim rule, consumer |

## Data Structures & Interfaces

```python
# claims-api rules.py (pure)
class OnReview(Enum): SAVE; NOT_DECIDED; ALREADY_REVIEWED
def may_decide(role: Role, status: ClaimStatus, reviewed: bool) -> bool
def on_review(status: ClaimStatus, reviewed: bool) -> OnReview
def check_feedback(verdict: Verdict, corrections: list[Correction]) -> list[FieldProblem]   # empty: fine
def check_decision(claimed_cents: int, has_assessment: bool, decision: ReviewDecision) -> list[FieldProblem]
def history_by(actor: str, claimant_id: str) -> Literal["CLAIMANT", "SYSTEM", "STAFF"]
REVIEWED_SUMMARY: dict[Outcome, str]

# claims-api reviews.py
async def list_for_staff(engine, caller, status: ClaimStatus | None, limit: int, cursor: str | None) -> ReviewClaimPage
async def read_for_staff(engine, caller, claim_id: UUID) -> ReviewClaim
async def decide(engine, caller, claim_id: UUID, decision: ReviewDecision, now: datetime) -> ReviewClaim

# adjudicator feedback.py
class Store(Protocol):
    async def keep(self, event: Event, reviewed: Reviewed) -> Kept        # SAVED | REPEATED; PermanentError if unknown
class Feedback:
    async def handle(self, event: Event) -> None
```

```ts
// web
interface Session { role(): Promise<Role> }   // added
interface Api {
  listReviewClaims(status?: ClaimStatus, cursor?: string): Promise<ReviewClaimPage>;
  getReviewClaim(claimId: string): Promise<ReviewClaim>;
  decideClaim(claimId: string, decision: ReviewDecision): Promise<ReviewClaim>;
}
function compare(claim: Claim, assessment: unknown): Comparison[]      // field, claimed, found, differs
function checkDecision(claim: ReviewClaim, draft: DecisionDraft): FieldProblem[]
```

## Techniques

- **Access in SQL, not after loading.** One condition, `staff_may_see`, is used by every staff query, as 7.3 asks. 404
  for everything outside it.
- **Row lock plus unique key.** `FOR UPDATE` serialises two decisions on one claim. The unique `claim_reviews.claim_id`
  catches anything the lock misses. Both lead to the same 409.
- **Outbox** for `claim.reviewed.v1`, in the same transaction (Constitution VI). claims-worker's relay already sends
  every topic.
- **The claimant model has no staff fields.** Hiding by leaving out, as in 022, not by filtering at the end.
- **Untrusted text** (AI notes, document text, the note) is rendered by React as text. The API returns it unchanged as
  JSON.
- No new dependency in any service.

## Test Approach

Database code is tested as in 022: the fake `Engine` records each statement as PostgreSQL would get it, and answers from a
script. Real PostgreSQL waits for 045.

| AC | Test file | Type |
| --- | --- | --- |
| AC-1, AC-4, AC-6 | `claims-api/tests/test_auth.py` (table 7.2 over the new routes), `test_review_access.py` | unit |
| AC-2, AC-3, AC-5 | `test_review_access.py`: the compiled `staff_may_see` in every staff query; empty groups; own claim; drafts | unit |
| AC-7, AC-8, AC-9 | `test_reviews.py`: order, page size, cursor round trip, filter, `reviewed`; web `review-list.test.tsx` | unit |
| AC-10, AC-11, AC-12 | `test_reviews.py` (all codes, assessment unchanged); web `review-page.test.tsx`, `compare.test.ts` (markup shown as text) | unit |
| AC-13, AC-15 | `test_review_rules.py`: both sides of every limit (2 and 3 characters, claimed amount and one cent more, 10 and 11 corrections, a field twice, each field's kinds); web `check-decision.test.ts` | unit |
| AC-14, AC-18 | `test_reviews.py`: `SUBMITTED` → 409, reviewed → 409, unique violation → 409, second request changes nothing | unit; 045 two at once |
| AC-16, AC-17 | `test_reviews.py`: statements of one transaction in order, event body against `claim.reviewed.v1.schema.json`; no UPDATE or DELETE on `claim_reviews` or `claim_history` anywhere (source search) | unit; 045 all-or-nothing |
| AC-19, AC-20 | `test_claim_view.py`: reviewed claim as claimant, no staff field in the JSON, `by` mapping | unit |
| AC-21, AC-22 | `adjudicator/tests/test_feedback.py`: save, repeat, unknown claim, wrong form, no feedback | unit |
| AC-23 | `test_feedback.py`: `accuracy()` compiles against the tables | unit; 045 counts |
| AC-24 | Hand walk (§9) | manual; 045 |
| AC-25 | — | 045 |
| AC-26 | `test_reviews.py`, `test_feedback.py`: log lines checked for note, comment, values, amounts, IDs | unit |

## Risks & Mitigations

- **Connections in the adjudicator.** A second consumer shares the pool of 2 (LLD 4.4). Feedback events are rare and
  each holds a connection for one short transaction, so the budget stays. If tests show waiting, the pool goes to 3 and
  LLD 4.4 is recomputed (24 ≤ 25). Noted, no spike.
- **`IN ()` with an empty group list.** SQLAlchemy renders an empty `IN` as a false expression; a test checks the compiled
  SQL so that it never turns into "all".
- **The contract grows past Q4.** (c) and (d) are needed by AC-10 and AC-20 but were not in Q4. The spec gets a Changelog
  line and Q4 is updated before any code (P2).
- **Token claims in the web.** The emulator's tokens carry the role as the real ones do (001). If `getIdTokenResult` does
  not show it there, the link falls back to asking `listReviewClaims` once and hiding on 403. Checked in the first web task.
- Three services in one feature: task groups per service, contract task first, as in 022.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved; P1 to P3 were written into it, with a Changelog line, before any code |
| II. Test-gated delivery | ✅ | Pure rules test-first; database through the recording fake; slow tests listed for 045 |
| III. Small dependencies | ✅ | None added |
| IV. Memory maintained | ✅ | D-029 for P1 to P4; learnings as found |
| V. Services independent | ✅ | Contract first; adjudicator reads only the event; claims-api never reads `adjudication` |
| VI. Events never lost, safe to repeat | ✅ | Outbox in the decision transaction; `ai-feedback` uses `first_time` and a unique key; repeat test |
| VII. AI reports, rules decide | ✅ | A person decides; the AI result is never changed; feedback stored beside it |
| VIII. Local first | ✅ | All in Docker; no cloud resource |
| IX. Secure and fictional | ✅ | Access in SQL, 404 outside it; no note, comment, values or IDs in logs; separation of duties (P1) |
| X. Asynchronous Python | ✅ | Same async engine and consumer as before |

## Points for the User (accepted as recommended, 2026-12-21)

- **P1 — Own claims stay out of all staff views (changes Q5).** Q5 said an adjudicator's own claim appears in their list
  without a form. But the staff page shows `SUSPICIOUS_CONTENT` and the AI report. An adjudicator would learn what the
  system suspects about their own claim, which every claimant is denied (022). _Recommended:_ staff views and staff
  document access never include the caller's own claims, for adjudicators and admins alike. They see their own claims
  only as claimants. AR-4 still holds, now through 404 instead of 403. AC-5 changes to "… gets 404 on every staff
  endpoint for their own claim". Docs 07 7.2 gets one sentence.
- **P2 — Two more contract additions (extends Q4).** `review.previous_reason_codes`, so that staff keep the rules' codes
  after a review (Q2, AC-10). History `by` for everyone and `actor` and `note` for staff (AC-10, AC-20). All optional and
  backward compatible. _Recommended:_ accept, and update Q4 in the spec.
- **P3 — AC-23 proof.** Counting rows is SQL, which the 10-second tests cannot run. _Recommended:_ the unit test checks that
  the query is built from the real tables; the counts are proven in PostgreSQL in 045. AC-23 is changed to say so.
- **P4 — Where staff pages live.** _Recommended:_ in the same web app, under `/reviews`, with the link shown by the role
  in the token. A separate staff app would mean a second build and a second sign-in for one list and one page.
