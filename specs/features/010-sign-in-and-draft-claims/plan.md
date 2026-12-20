# 010 — Sign-in and Draft Claims · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Contract first.** One small change to `claims-api.v1.yaml`: unknown fields in a new claim are refused, which AC-9 needs
and the contract does not say yet. Nobody uses the API, so nothing breaks. Own commit.

**§2 Who is calling.** `auth.py` verifies the token with `firebase-admin`, in a thread, because it can download Google's
keys. Every failure becomes the same 401. The result is a `Caller` with user ID, role and claim types.

**§3 The local stand-in is weaker.** Tried on 2026-12-20: in emulator mode the library accepts **expired** tokens and
tokens with a **changed role**, because emulator tokens have no signature. Two consequences:

- AC-1 is tested against the real verification with a key made in the test. This works without a Google account: wrong key,
  expired, other project, other issuer and missing user were all refused.
- The emulator setting must never reach the cloud. The service refuses to start if `FIREBASE_AUTH_EMULATOR_HOST` is set on
  Cloud Run, which is recognised by `K_SERVICE`.

**§4 What they may do.** One table in `auth.py` gives each role its permissions. A route asks for one with
`Depends(allowed("claim:create"))`, or is marked public. A test walks over all routes and fails if one has neither. Who
owns a claim is checked in the database query itself, so "not yours" and "does not exist" give the same 404.

**§5 Saving.** One transaction writes claim, documents and the first history entry. The unique pair of user and
idempotency key settles double clicks: `INSERT … ON CONFLICT DO NOTHING`, then read the winner. Ten at once gave one claim
in the trial. A hash of the checked request tells "repeated" from "same key, other content".

**§6 Tables.** Alembic creates `claims`, `documents`, `claim_history` and the three eventkit tables. Columns for later
features (`decision`, `assessment`, `claim_reviews`, `access_changes`) are added by those features. Locally a one-shot
container, `claims-migrate`, runs before the API. On Google Cloud the same image runs as a job.

**§7 Errors and logs.** One middleware gives each request its trace ID, writes one log line and turns unexpected errors
into a problem document. The log uses the route pattern, not the address, and has no field values.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | Unknown fields refused |
| `services/claims-api/claims_api/main.py` | modify | Build the app: settings, middleware, routes |
| `…/settings.py` | new | Environment variables, checked at start |
| `…/auth.py` | new | Token, `Caller`, permission table |
| `…/errors.py` | new | Problem documents, request middleware |
| `…/routes.py` | new | `createClaim`, `getClaim`, `ready` and their models |
| `…/claims.py` | new | Create and read a claim |
| `…/rules.py` | new | Limits, future date. No I/O. |
| `…/database.py` | new | Tables and queries |
| `services/claims-api/migrations/` | new | Alembic, first migration |
| `services/claims-api/tests/` | new | Tests below |
| `services/claims-api/{pyproject.toml,Dockerfile}`, `compose.yaml` | modify | Libraries, eventkit, migration container, settings |
| `tests/e2e/test_claims.py` | new | All five users against the running system |
| `infra/local/README.md` | modify | Expired and changed tokens are accepted locally |

## Data Structures & Interfaces

```python
@dataclass(frozen=True)
class Caller:
    user_id: str
    role: Role  # CLAIMANT, ADJUDICATOR, ADMIN
    claim_types: frozenset[str]


PERMISSIONS: dict[Role, frozenset[str]]
# claim:create, claim:read-own, claim:submit-own            everyone
# review:read, review:decide                                adjudicator
# review:read, user:read, user:manage, failure:read, failure:replay    admin


async def create_claim(connection, caller, key: UUID, new: NewClaim, now: datetime) -> Claim: ...  # or KeyReused
async def read_own_claim(connection, caller, claim_id: UUID) -> Claim | None: ...
def is_future(service_date: date, now: datetime) -> bool: ...  # compared with the date at UTC+14
```

| Error code | Status |
| --- | --- |
| `UNAUTHENTICATED` | 401 |
| `FORBIDDEN` | 403 |
| `NOT_FOUND` | 404 |
| `IDEMPOTENCY_KEY_REUSED` | 409 |
| `VALIDATION_FAILED`, with `errors` per field | 422 |
| `INTERNAL_ERROR` | 500 |
| `DATABASE_UNAVAILABLE` | 503 |

Settings: `DATABASE_URL`, `GCP_PROJECT`, `ALLOWED_ORIGINS`, and locally `FIREBASE_AUTH_EMULATOR_HOST`. A missing one stops the
start.

## Techniques

- **Libraries:** `firebase-admin` (43 MB with everything it needs), `sqlalchemy`, `asyncpg`, `alembic`, and eventkit. All
  are already in `tech-stack.md`; nothing new to approve.
- **Speed:** checking a token took under 0.1 ms. Google's keys are kept by the library, so only the first check waits.
- **Database:** pool of 4, 10 s connect limit, `pool_pre_ping` so that it recovers by itself, values hidden in errors.
- **Time** is passed in as an argument, so limits are tested without waiting.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1 | `tests/integration/test_sign_in.py`: real verification, own key | integration |
| AC-2 | `tests/e2e/test_claims.py` | e2e |
| AC-3, AC-5, AC-6 | `tests/test_auth.py`: every cell of table 7.2, every route | unit |
| AC-4 | `tests/integration/test_health.py`: PostgreSQL stopped and started | integration |
| AC-7, AC-8, AC-11, AC-12 | `tests/integration/test_claims.py` | integration |
| AC-9, AC-10 | `tests/test_rules.py`: both sides of each limit | unit |
| AC-13 | `tests/integration/test_migrations.py`: up, down, up; tables equal the code. `tests/e2e/test_claims.py` | integration, e2e |
| AC-14, AC-15, AC-16 | `tests/integration/test_http.py` | integration |
| Answers match the contract | `tests/test_openapi.py`, and each integration answer is checked | unit, integration |
| Speed, image size | Measured and noted in `tasks.md` | manual |

## Risks & Mitigations

- **The emulator setting in production** would switch off sign-in checks. §3: refuse to start, with a test.
- **The library needs Google credentials at start**, even to check a token. Present on Cloud Run; the emulator mode needs
  none; tests pass empty ones.
- **Alembic and eventkit** could drift apart. The migration test compares the database with the code.
- **A failed migration** would leave an old database with a new API. The API container starts only after it succeeded.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Every criterion has a test or a measurement |
| III. Small dependencies | ✅ | Only approved libraries |
| IV. Memory maintained | ✅ | Emulator finding recorded |
| V. Independent services | ✅ | Contract first, own commit; only claims-api changes |
| VI. Events never lost | — | Tables created here, first event in 012 |
| VII. AI reports, rules decide | — | Not touched |
| VIII. Local first | ✅ | No Google account needed, also not for tests |
| IX. Secure and fictional | ✅ | Refuse by default; no personal data in logs |
| X. Asynchronous Python | ✅ | Token check in a thread |
