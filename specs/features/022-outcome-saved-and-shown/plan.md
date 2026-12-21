# 022 — Outcome Saved and Shown · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

The work is done in three changes, in this order, as the service boundaries require:

1. the contract (§1);
2. claims-api and claims-worker (§2 to §6);
3. the website (§7).

The hand check of all samples (§8) comes last.

**§1 Contract first, its own change.** In `claims-api.v1.yaml`, `Claim.decision.reason_codes` gets this description: "The
codes behind the outcome. The claimant's own view leaves out `SUSPICIOUS_CONTENT`, so the list may be empty there." The
schema already allows an empty list, so no field, type or rule changes, and the change is backward compatible (D-026).
`web/src/api-types.ts` is generated again (`npm run api-types`), because `contract.test.ts` compares it with the
contract. The event `claim.adjudicated.v1` does not change.

**§2 Two columns and an index, migration 0002.** The diagram of the claims database already shows both columns.
- `claims.decision` (JSONB): stays null until the claim is decided. It holds:
  - the fields of `Claim.decision`: `approved_amount_cents`, `reason_codes` with every code, `summary`, `decided_by`,
    `decided_at`;
  - `adjudication_id`, so that each outcome can be traced to the adjudicator's row.
- `claims.assessment` (JSONB, `none_as_null`): what the AI reported, exactly as received.

The database checks two things itself:
- `ck_claims_decision`: `(status IN ('DRAFT', 'SUBMITTED')) = (decision IS NULL)`;
- `assessment` is null or a JSON object.

The new index `ix_claims_waiting` is on `submitted_at`, with `WHERE status = 'SUBMITTED'`. It serves the check for stuck
claims and stays small, because claims leave that status quickly.

Columns, rather than the decision in a separate table, follow the diagram and LLD 4.4. One row read gives the claimant
everything.

**§3 Saving an outcome: one transaction.** eventkit's consumer (group `claims-results`, topic `claim.adjudicated.v1`, dead
letters to `claims.dead-letter.v1`) calls `Results.handle(event)`.

1. **Check.** A wrong `event_type` or a body that does not fit the contract raises `PermanentError` (AC-8). The error text
   lists field names only (as in 021), never values. Unknown fields are ignored.
2. **Save.** `store.save(outcome)` runs one transaction:
   - `first_time(connection, "claims-results", event)`. If the event was handled before: nothing, log
     `event_already_processed` (AC-5).
   - `SELECT status FROM claims WHERE id = … FOR UPDATE`.
   - `rules.on_outcome(status)` (pure) says what to do:

     | Status of the claim | Action | AC |
     | --- | --- | --- |
     | none (unknown claim), `DRAFT` | raise `PermanentError`: rollback, event dead, warning from eventkit | AC-7 |
     | `NEEDS_REVIEW`, `APPROVED`, `REJECTED` | change nothing; keep the `processed_events` row; warning `outcome_ignored` with claim ID, event ID, status | AC-6 |
     | `SUBMITTED` | `UPDATE claims SET status, decision, assessment WHERE id = … AND status = 'SUBMITTED'`; insert into `claim_history` (status, actor `system`, at = `decided_at`) | AC-1 to AC-4 |

3. **Log.** `outcome_saved` with outcome only (AC-21). Claim ID, event ID and trace come from `log_fields` and eventkit.

Everything is in one transaction, so outcome, history entry, AI report and the `processed_events` row are kept together
or not at all (AC-4). The row lock and `WHERE status = 'SUBMITTED'` (LLD 4.3) mean that a final outcome is never
overwritten, even by a person's review in 023. A lost database is handled by eventkit: it pauses and repeats the event
(AC-20).

**§4 The claimant's view.** `claims.Claim` gets `decision: Decision | None`, left out while it is empty, as `submitted_at`
is today. The pure function `rules.for_claimant(codes)` removes `SUSPICIOUS_CONTENT`. `summary` is already the adjudicator's
neutral text "A person will check your claim." (D-025). `decided_by` is `SYSTEM` until 023. The claimant's models have no
field for the AI report, so no endpoint can return it (AC-3). The staff view that keeps every code is built in 023.

**§5 Stuck claims.** `stuck.py`: `StuckCheck(engine, settings, clock, sleep).run(stop)` checks at start, then after every
interval, until `stop`.
- **The query.** One query returns at most 100 rows, oldest first, with `count(*) OVER ()` as the total:
  `SELECT id, submitted_at, count(*) OVER () FROM claims WHERE status = 'SUBMITTED' AND submitted_at < :limit ORDER BY submitted_at LIMIT 100`.
  The window count is computed before `LIMIT`, so one query gives both.
- **The log lines.**
  - `claim_stuck` (warning) for each row, with `claim_id` and `minutes_waiting` only (AC-14);
  - then, if the total is over 100, one `claims_stuck_not_listed` with the number left out (AC-15).
- **Read only.** The check never writes (AC-17).
- **Failures.** A failed check logs `stuck_check_failed` with the error type only and tries again at the next interval. A
  database outage must not stop claims-worker, which also sends events.

**§6 claims-worker.** `worker.run` gets one `TaskGroup` with three parts:
- `OutboxRelay`;
- `EventConsumer(…, "claims-results", ["claim.adjudicated.v1"], Results(Database(engine)).handle, "claims.dead-letter.v1")`;
- `StuckCheck`.

If one part fails, the program ends and is started again (LLD 4.8). The pool stays at 3 connections (LLD 4.4); the three
parts share it.

New settings, in `WorkerSettings.from_env`:
- `STUCK_AFTER_MINUTES`: default 15, at least 1;
- `STUCK_CHECK_MINUTES`: default 5, at least 1.

A value that is not a whole number, or is too small, stops claims-worker at start, naming the setting (AC-16).
`DATABASE_URL` moves into the same class.

`compose.yaml` needs nothing new: claims-worker already waits for the topics, and the defaults apply.

**§7 Website.** `ClaimPage.tsx`:
- **The outcome.** When `claim.decision` is set, an "Outcome" section shows `summary`, the decision date and, for
  `APPROVED`, "Approved amount" (AC-9).
- **What is never shown.** Reason codes, `decided_by` and the AI report (AC-12).
- **Polling.** The hook `useOutcome(api, claim)` asks `getClaim` again every 5 seconds while the status is `SUBMITTED`. It
  stops on a change of status, after 2 minutes (24 requests), or when the page is left (AC-11). A failed request is ignored;
  the next one tries again. After 2 minutes without an outcome the page says "This takes longer than usual. Look again
  later."
- **The announcement.** A `role="status"` region, present from the start so that screen readers watch it, receives
  "Your claim has an outcome: Approved" (or Rejected, In review) when the status changes (AC-13).

The list already shows *Approved*, *Rejected* and *In review* through `parts.tsx`, so it needs no change. Only a test is
added.

**§8 All samples, once by hand.** With `docker compose up --build --wait`, a script in the scratchpad goes through claims-api
for each sample, as a claimant would:
1. signs in with the auth emulator;
2. creates the claim, uploads the documents and submits;
3. asks `getClaim` every second for up to 60 s.

It compares status and reason codes with each `claim.json`, checks that sample 07's view has `reason_codes: []` and that
sample 08 is refused at submit, and searches the worker's logs for private values (AC-18, AC-21). The repeatable test is
on the 045 list.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | §1 description of `reason_codes` (own change, first) |
| `services/web/src/api-types.ts` | regenerate | §1 |
| `services/claims-api/claims_api/rules.py` | modify | `on_outcome`, `for_claimant`, `Outcome`; stuck limits |
| `services/claims-api/claims_api/results.py` | new | `Adjudicated` (form of the event), `Results.handle`, `Store` |
| `services/claims-api/claims_api/database.py` | modify | Columns, check, index; `Database.save` (§3); `find_stuck` |
| `services/claims-api/claims_api/stuck.py` | new | §5 |
| `services/claims-api/claims_api/claims.py` | modify | `Decision` in `Claim`, filled through `for_claimant` |
| `services/claims-api/claims_api/settings.py` | modify | `WorkerSettings` |
| `services/claims-api/claims_api/worker.py` | modify | Three parts (§6) |
| `services/claims-api/migrations/versions/0002_outcomes.py` | new | §2 |
| `services/claims-api/tests/test_results.py`, `test_stuck.py`, `test_claim_view.py` | new | Small tests |
| `services/claims-api/tests/test_rules.py`, `test_worker.py` | modify | Small tests |
| `services/claims-api/README.md` | modify | Settings, consumer, status |
| `services/web/src/features/claims/ClaimPage.tsx`, `use-outcome.ts` | modify / new | §7 |
| `services/web/src/features/claims/outcome.test.tsx` | new | Page tests with fake timers |
| `docs/gcp/03-low-level-design.md` (4.4, 4.5), `docs/system/04-failure-handling.md`, `specs/architecture.md` | modify | Columns, consumer, settings of the check |

## Data Structures & Interfaces

```python
# rules.py
class Outcome(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class OnOutcome(Enum):
    SAVE = "save"
    IGNORE = "ignore"  # decided already, or by a person
    FAULT = "fault"  # unknown claim or draft: dead event


def on_outcome(status: ClaimStatus | None) -> OnOutcome: ...
def for_claimant(codes: list[str]) -> list[str]: ...  # without SUSPICIOUS_CONTENT


# results.py
class Adjudicated(BaseModel):  # strict; extra fields ignored
    claim_id: UUID
    adjudication_id: UUID
    outcome: Outcome
    approved_amount_cents: int  # >= 0
    currency: Literal["USD"]
    reason_codes: list[ReasonCode]  # at least 1; ReasonCode in rules.py
    summary: str  # at most 500
    decided_at: datetime  # with time zone
    assessment: _Assessment | None = None  # checked as the schema does; only the raw value is stored (D-027)


def read(event: Event) -> tuple[Adjudicated, dict[str, Any] | None]: ...  # outcome and raw AI report, or PermanentError


class Saved(Enum):
    SAVED = "saved"
    REPEATED = "repeated"
    IGNORED = "ignored"


class Store(Protocol):  # Database in database.py; tests use one in memory
    async def save(
        self, event: Event, outcome: Adjudicated, raw_assessment: Any
    ) -> tuple[Saved, ClaimStatus | None]: ...


class Results:
    def __init__(self, store: Store) -> None: ...
    async def handle(self, event: Event) -> None: ...


# stuck.py
@dataclass(frozen=True)
class Stuck:
    claim_id: UUID
    submitted_at: datetime


class StuckCheck:
    def __init__(
        self,
        find: Callable[[datetime, int], Awaitable[tuple[list[Stuck], int]]],
        after: timedelta,
        every: timedelta,
        now: Callable[[], datetime] = ...,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None: ...
    async def run(self, stop: asyncio.Event) -> None: ...
    async def check_once(self) -> None: ...


# claims.py: in the claimant's Claim
class Decision(BaseModel):
    approved_amount_cents: int
    reason_codes: list[str]
    summary: str
    decided_by: Literal["SYSTEM", "ADJUDICATOR"]
    decided_at: datetime
```

```ts
// web: features/claims/use-outcome.ts
export function useOutcome(api: Api, claim: Claim | undefined, update: (claim: Claim) => void): {
  waitedTooLong: boolean;
  announcement: string;
};
```

| Setting (claims-worker) | Meaning |
| --- | --- |
| `STUCK_AFTER_MINUTES` | A claim `SUBMITTED` for longer than this is reported. Default 15; 1 or more. |
| `STUCK_CHECK_MINUTES` | Time between checks. Default 5; 1 or more. |

## Techniques

- **Libraries:** none new. Python: `pydantic`, `sqlalchemy`, `asyncpg`, eventkit. Web: React and Vitest's fake timers.
- **Time is an input:** `StuckCheck` takes `now` and `sleep`; the page tests use `vi.useFakeTimers()`. No test waits.
- **No connection held while waiting:** the check takes a connection for its one query only.
- **Privacy:** the logs of §3 and §5 hold no amount, summary, claimant ID or AI report. Pydantic error texts are reduced to
  field names before `PermanentError` is raised, because eventkit stores error texts in `failed_events`.
- **Trace:** eventkit restores the trace from the Kafka header, so `outcome_saved` carries the trace of the submit.
- **Repeat safety:** `processed_events` for exact repeats, plus the row lock and status check for late or crossing events.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1 | `test_results.py`: a `SUBMITTED` claim gets status, decision (all fields, `SYSTEM`) and AI report from the event | unit |
| AC-2 | `test_results.py`: one history entry, actor `system`, at `decided_at` | unit |
| AC-3 | `test_results.py`: AI report stored exactly as received, extra fields included, or null; `test_claim_view.py`: no field of the claimant's `Claim` or OpenAPI answer is named `assessment` | unit |
| AC-4 | `test_results.py`: the in-memory store saves everything or nothing when a step fails | unit; 045 real PostgreSQL |
| AC-5 | `test_results.py`: the same event twice: one history entry, `event_already_processed` | unit; 045 |
| AC-6 | `test_rules.py` (`on_outcome` for every status); `test_results.py`: decided claim unchanged, warning with status | unit |
| AC-7 | `test_results.py`: unknown claim and draft raise `PermanentError` and change nothing | unit |
| AC-8 | `test_results.py`: wrong type, missing field, wrong code, empty `reason_codes` raise `PermanentError` without values in the text; extra field accepted | unit |
| AC-9 | `outcome.test.tsx`: page shows summary, date, approved amount; `claims.test.tsx`: list shows each final status | unit |
| AC-10 | `test_rules.py` (`for_claimant`); `test_claim_view.py`: a stored decision with `SUSPICIOUS_CONTENT` reaches the claimant with `[]` | unit |
| AC-11 | `outcome.test.tsx`: asks every 5 s, shows the outcome; stops after 24 requests, on leaving the page, and after the outcome | unit |
| AC-12 | `outcome.test.tsx`: no reason code and no AI text in the page, even when the API answer contains codes | unit |
| AC-13 | `outcome.test.tsx`: the status region announces the outcome | unit; keyboard in 045 |
| AC-14 | `test_stuck.py`: one `claim_stuck` per claim with ID and minutes only; checks at start and every interval | unit |
| AC-15 | `test_stuck.py`: 100 lines and one `claims_stuck_not_listed` with the rest | unit |
| AC-16 | `test_worker.py`: defaults; `0`, `-1`, `abc` stop the start with the setting's name | unit |
| AC-17 | `test_stuck.py`: the check only calls `find`; `database.find_stuck` is a `SELECT` (statement text checked) | unit |
| AC-18 | Script in the scratchpad (§8) | by hand; 045 |
| AC-19, AC-20 | — | 045 |
| AC-21 | `test_results.py`, `test_stuck.py`: formatted JSON logs (capsys, as in 021) hold IDs and outcome but none of a marker amount, summary, claimant ID or AI note | unit |

`test_worker.py` also covers: the worker is ready only while running, and it ends if any of its three parts fails. The
migration is checked with `alembic check` against the running database (as in 021).

## Risks & Mitigations

- **The in-memory store can hide a mistake in the SQL.** `Database.save` is tested only in 045. Mitigation: it is short, it
  follows `submit_claim`'s pattern, and the hand check (§8) runs it against PostgreSQL for all samples.
- **The page goes on asking after it was left, or asks twice at once.** Mitigation: the effect clears its timer on cleanup,
  and a test leaves the page and moves the timers on.
- **An existing claim breaks the new check in the migration.** Local claims decided by nobody are all `DRAFT` or
  `SUBMITTED`, so `decision IS NULL` holds. Mitigation: the migration adds the check after the columns. A wrong row would
  make it fail loudly rather than pass silently.
- **Outcomes from before 022 are waiting in Kafka.** The topic holds the outcomes of claims the adjudicator decided in 021
  locally. These are real claims of the local database, so they are saved when the consumer starts. That is correct, and
  part of the hand check.

No spike is needed: every technique is already used in this repository.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-21 (D-026) |
| II. Test-gated delivery | ✅ | Small tests for every AC that allows one; slow ones listed for 045 |
| III. Small dependencies | ✅ | No new library |
| IV. Memory maintained | ✅ | D-026; learnings added if any arise |
| V. Independent services | ✅ | Contract changed first, on its own; claims-api reads only its own database |
| VI. Events never lost | ✅ | One transaction with `processed_events`; status check; eventkit pauses when the database is away |
| VII. AI reports, rules decide | ✅ | The AI report is stored for staff only; the outcome comes from the adjudicator's rules |
| VIII. Local first, cost aware | ✅ | Runs in Docker; the check is one small indexed query |
| IX. Secure and fictional | ✅ | Suspicion hidden from claimants; no private values in logs or error texts |
| X. Asynchronous Python | ✅ | asyncpg only; no blocking call added |

## Changelog

- 2026-12-21 — Written. Approved with `/spec-tasks 022`: the "takes longer" note (§7), the store in memory for the fast
  tests, and saving the outcomes of 021 still waiting in the local Kafka, as proposed.
- 2026-12-21 — T021: the AI report in the event is checked against the schema's fields and types, and texts PostgreSQL
  cannot store make the event dead; `read(event)` returns the outcome and the raw report; `ReasonCode` added to `rules.py`
  (D-027).
- 2026-12-21 — T022: `decision` is also `none_as_null`, so a Python `None` is SQL NULL and never JSON `null`, which would
  break `ck_claims_decision`.
- 2026-12-21 — T030 to T035: `Store.save(event, claim_id, apply)` instead of `save(event, outcome, raw_assessment)`;
  `apply` comes from `Results` and uses `on_outcome`, so the store, and the one in memory, hold no rules. `find_stuck` is
  a method of `Database`. The stuck check's wait ends at once when claims-worker stops. The announcement region is
  visible, not hidden.
