# 021 — Adjudicator · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 One claim, three short transactions.** The consumer of eventkit calls `handle(event)` for each `claim.submitted.v1`. No
database connection is held while the AI agent works.

| Step | What happens | Database |
| --- | --- | --- |
| 1 Open | Add a row for the claim if there is none; read outcome and saved facts. Outcome there: done. | Transaction 1 |
| 2 Ask | Only if rule 1 does not match and no facts are saved: ask the AI agent (§3) | None |
| 3 Keep facts | Save the facts, only if none are saved yet | Transaction 2 |
| 4 Decide | Lock the row, read it again, apply the rules to the facts **in the row**, save the outcome and the event | Transaction 3 |

Step 4 does nothing if an outcome is there. Because it locks the row and uses only saved facts, two instances give one outcome
and one event, and the facts in the event are always those behind the outcome. The unique claim ID makes repeated events
harmless, so `processed_events` is not needed here.

A crash after step 3 costs nothing. A crash between the AI's answer and step 3 costs one more AI call; that gap is
milliseconds long and cannot be closed.

**§2 Rules.** `rules.py` is pure: claim, facts and limits go in, a decision comes out. Rule 1 is its own function, because it runs
before the AI agent is asked; `decide` calls it first as well, so the order lives in one place. Names are compared in lower case
with all punctuation and spaces removed. A name with nothing left counts as missing.

**§3 Asking the AI agent.** One attempt ends in one of four ways:

| Answer | Meaning | What follows |
| --- | --- | --- |
| 200 in the right form | Facts | Step 3 |
| 429, 5xx, lost connection, 45 s without an answer | Try again | After about 2 s, then about 8 s; after the third attempt, no facts |
| 422, or 200 in the wrong form | Give up | No facts |
| 401, 403, 404, or no Google token | Our setup is wrong | `DependencyUnavailable`: eventkit pauses, logs `consumer_paused` and repeats the claim |

Any other answer, such as 400 or a redirect, is unexpected. It raises an error, so eventkit sets this one claim aside and goes on.
"No facts" is not saved as such; rule 2 then applies in step 4.

"Right form" also means: at most 500 KB, no `NaN`, and no NUL or broken characters in any text. PostgreSQL refuses those
characters, and the claim would otherwise end as a dead event instead of with a person.

**§4 Facts stay as received.** Our model only checks the answer. What is saved and sent on is the received JSON itself, with
fields we do not know. PostgreSQL keeps all values but may change the order of the fields.

**§5 Google token.** `AI_AGENT_AUTH=google` fetches an ID token for the address of the agent, in a thread, and keeps it until
shortly before it ends. `none` sends no token. There is no default, so a cloud deployment cannot forget it.

**§6 Running.** `service.py` runs the consumer and the outbox relay together; if one fails, the program ends and is restarted.
The database pool has 2 connections. Migrations use Alembic as in claims-api, in a one-shot container `adjudication-migrate`.

**§7 Facts of the samples.** The rules must be tested with what the fake reader reports, but a service may not read another
service's files. The script for the samples therefore also writes `tests/samples/<scenario>/facts.json`, in the form of the
contract. ai-agent tests that its reader gives exactly these facts; the adjudicator tests that they lead to the expected outcome.
The copy of the rules in ai-agent's `test_fake.py` is then deleted, as planned in 020.

**§8 Later features.** The table `assessment_feedback` and the second consumer come with 023.

## Files

| File in `services/adjudicator/` | Change | Purpose |
| --- | --- | --- |
| `adjudicator/rules.py` | new | The nine rules, limits, fixed texts; no input or output |
| `adjudicator/messages.py` | new | Form of the received event and of the facts; builds the event to send |
| `adjudicator/agent.py` | new | Asks the AI agent: attempts, waits, token |
| `adjudicator/database.py` | new | Table `adjudications`, the three transactions |
| `adjudicator/adjudication.py` | new | `handle`: the steps of §1 |
| `adjudicator/settings.py` | new | Environment variables, checked at start |
| `adjudicator/service.py`, `__main__.py` | modify | Start consumer and relay |
| `alembic.ini`, `migrations/` | new | First migration, with eventkit's tables |
| `Dockerfile`, `pyproject.toml`, `uv.lock`, `README.md` | modify | Migrations in the image, libraries, settings |
| `tests/` | new / modify | Small tests |

Outside, each as its own change: `compose.yaml` (settings, `adjudication-migrate`); `scripts/generate_sample_documents.py`,
`tests/samples/*/facts.json` and `services/ai-agent/tests/test_fake.py` (§7); `docs/gcp/03-low-level-design.md` (names of the settings).
No contract changes.

## Data Structures & Interfaces

```python
@dataclass(frozen=True)
class Limits:
    window_days: int = 180
    min_confidence: float = 0.80
    auto_approval_cents: int = 100_000


@dataclass(frozen=True)
class Decision:
    outcome: Outcome
    reason: Reason  # its fixed text: TEXTS[reason]
    approved_cents: int


def too_old(claim: Claim, limits: Limits) -> bool: ...
def decide(claim: Claim, facts: Facts | None, limits: Limits) -> Decision: ...


class Agent:
    async def ask(self, claim: Claim) -> dict[str, Any] | None: ...  # the received JSON; None: no usable answer


class Store(Protocol):  # database.py; tests use one in memory
    async def open(self, claim_id: UUID, event_id: UUID) -> Saved: ...  # decided or not, facts
    async def keep_facts(self, claim_id: UUID, facts: dict[str, Any]) -> None: ...
    async def finish(self, claim: Claim, conclude: Conclude) -> Decision | None: ...  # None: decided before


# Saved facts and the row's ID in; outcome and the event to send out. finish calls it inside its transaction.
type Conclude = Callable[[dict[str, Any] | None, UUID], tuple[Decision, Event]]
```

`adjudications`: `id`, `claim_id` (unique), `source_event_id`, `assessment` (JSON), `model`, `prompt_version`, `outcome` (null while
in progress), `reason_codes`, `approved_amount_cents`, `created_at`, `decided_at`. The database itself checks that outcome,
reason and `decided_at` are all set or all empty, and that only an approval has an amount.

| Setting | Meaning |
| --- | --- |
| `DATABASE_URL`, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH` | As in claims-worker |
| `AI_AGENT_URL` | Address of the AI agent |
| `AI_AGENT_AUTH` | `none` or `google`. No default. |
| `CLAIM_WINDOW_DAYS` | Default 180; 1 or more |
| `MIN_CONFIDENCE` | Default 0.80; from 0 to 1 |
| `AUTO_APPROVAL_LIMIT_CENTS` | Default 100000; 0 or more |

**Fixed texts for the claimant**

| Reason code | Text |
| --- | --- |
| `ALL_CHECKS_PASSED` | Your claim matches the invoice and has been approved. |
| `SERVICE_DATE_TOO_OLD` | The treatment was too long ago. Claims must be submitted within 180 days. |
| `AMOUNT_EXCEEDS_INVOICE` | You claimed more than the total of the invoice. |
| `NO_VALID_INVOICE` | We could not find one clear invoice in your documents. A person will check your claim. |
| `LOW_CONFIDENCE` | Your documents are hard to read. A person will check your claim. |
| `DETAILS_MISMATCH` | The details on the invoice differ from your claim. A person will check your claim. |
| `ABOVE_AUTO_APPROVAL_LIMIT` | Claims of this amount are always checked by a person. |
| `ASSESSMENT_UNAVAILABLE` | We could not check your documents automatically. A person will check your claim. |
| `SUSPICIOUS_CONTENT` | A person will check your claim. |

The number in the second text comes from the setting.

## Techniques

- **Libraries:** `httpx`, `sqlalchemy`, `asyncpg`, `alembic`, `pydantic`, `google-auth`. All are approved in `specs/tech-stack.md`
  and used elsewhere in the repository, so nothing new needs approval.
- **Time is an input:** `Agent` gets the waiting function, the random source and its 45 seconds as parameters. Tests wait for
  nothing.
- **Privacy:** Pydantic's error texts contain the wrong values. They are replaced by field names before an error is raised,
  because eventkit logs and stores error texts. Our own warnings name only the status code.
- **Trace:** eventkit restores the trace from the Kafka header. `Agent` sends it as `traceparent`; `add_event` saves it with the
  new event.

## Test Approach

Small tests only. The network is `httpx.MockTransport`; the database is a `Store` in memory.

| AC | Test | Type |
| --- | --- | --- |
| AC-1 to AC-5 | `test_rules.py`: table of cases, both sides of each limit, several conditions at once | unit |
| AC-6 | `test_samples.py`: `claim.json` and `facts.json`, submitted 14 days after the newest service date, so it never goes stale | unit |
| AC-7 | `test_settings.py` | unit |
| AC-8 | `test_adjudication.py`: an agent that fails the test when asked | unit |
| AC-9 to AC-13 | `test_agent.py`: each status code, lost connection, timeout, wrong forms of §3, the request sent, both token settings | unit |
| AC-14 to AC-16, AC-18 | `test_adjudication.py`: order of steps; same event twice; second event; stop after step 3; changed facts | unit; PostgreSQL in 045 |
| AC-17, AC-23, AC-24, AC-26 | Real Kafka and PostgreSQL | 045 |
| AC-19, AC-20 | `test_messages.py`: event for every reason code against the contract; texts fixed and within 500 characters | unit |
| AC-21 | `test_agent.py` for the request; the new event keeps it through eventkit, already tested there | unit |
| AC-22 | `test_messages.py`: the contract's example passes, each missing or wrong field raises `PermanentError`, extra fields pass | unit |
| AC-25 | By hand once: start everything, submit samples 01 to 07, compare the rows and the events | manual; 045 |
| AC-27 | `test_adjudication.py`: marker words in claim, facts and errors never reach the log | unit |

The list for 045 in `specs/roadmap.md` gets one line for this feature.

## Risks & Mitigations

- **The SQL runs in no automated test before 045.** The in-memory store cannot show a wrong query or a missing lock. The check
  by hand (AC-25) runs every query once and repeats one event; two instances at once stay unproven until 045.
- **The AI agent is down for an hour.** Every claim of that hour goes to a person after about 10 seconds of attempts. That is the
  design (FR-10), and the share of `ASSESSMENT_UNAVAILABLE` is to be watched from 043 on.
- **A wrong setup stops all claims** (D-025). `consumer_paused` is logged at each repeat, at least every 30 seconds.
- **A set-aside event may be retried while another claim is handled.** Then one instance handles two claims for a moment, and
  both share the 2 connections. They only wait for each other, because no connection is held during an AI call.
- **Changed limits.** The row does not record which limits applied. They are part of the deployment; its history shows them.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Small tests first; slow ones listed for 045 |
| III. Small dependencies | ✅ | Only approved libraries |
| IV. Memory maintained | ✅ | D-025 |
| V. Independent services | ✅ | Own database; facts of the samples shared as test data, not by reading another service |
| VI. Events never lost | ✅ | Outcome and event in one transaction; unique claim ID; offset after the result |
| VII. AI reports, rules decide | ✅ | Pure rules; no usable answer leads to a person; facts, model and prompt version saved |
| VIII. Local first, cost aware | ✅ | Runs in Docker with the fake reader; saved facts prevent a second AI call |
| IX. Secure and fictional | ✅ | No private values in logs or error texts |
| X. Asynchronous Python | ✅ | Fetching the Google token blocks, so it runs in a thread |
