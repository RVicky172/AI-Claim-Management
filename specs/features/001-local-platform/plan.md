# 001 — Local Platform and eventkit · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- The user asked to proceed to implementation, 2026-12-20 -->

## Approach

**§1 Compose.** `infra/local/compose.yaml` adds PostgreSQL, Kafka, Kafka UI, the storage stand-in (`fake-gcs-server`) and
the Firebase Auth emulator, included by the root file. Two one-shot containers prepare them: `kafka-topics` and `setup`
(bucket and users). Kafka UI depends on both, because `--wait` otherwise treats a finished container as a failure.

**§2 PostgreSQL.** An init script creates two users and two databases and removes the default right to connect.

**§3 Users.** `setup` reads `.local/users.json`, or writes it with random passwords. It then loads the users into the
emulator with fixed IDs. The emulator keeps nothing, so this runs on every start, and IDs stay the same.

**§4 eventkit.** A library in `shared/eventkit`, used as a path dependency. Images get it through a named extra build context.

| Module | Content |
| --- | --- |
| `settings` | Kafka settings from environment variables; plain or Google sign-in |
| `events` | `Event`: the envelope, parse and create; the errors a handler can raise |
| `logs`, `tracing` | JSON logs; `traceparent` in a context variable |
| `tables` | `outbox`, `processed_events`, `failed_events`, added to the service's own metadata |
| `outbox` | `add_event(connection, …)` and `OutboxRelay` |
| `handling` | One attempt, and what its failure means; `first_time` |
| `consumer` | `EventConsumer`: poll, handle, commit; also runs the delayed retries |
| `failures` | Store, delayed retry, command line |

**§5 Consumer loop.** One event at a time. While a handler runs, the partitions are paused and polling continues, so Kafka
does not consider the consumer dead. Failures: `InvalidEvent` or `PermanentError` → dead at once;
`DependencyUnavailable` or a lost database → wait and repeat; anything else → three attempts, then set aside. To tell a
lost database from a bug, the consumer asks the database, because the exceptions are too varied to list.

**§6 Delayed retry.** `FailedEventRetrier` takes due rows with a 10-minute lease (`FOR UPDATE SKIP LOCKED`), so a crash
only delays the retry. Dead events add their dead-letter copy to the outbox in the same transaction.

**§7 Sending.** The relay holds its database transaction while Kafka confirms, with a 10-second limit. `LISTEN/NOTIFY` is not
used; it looks every 0.5 seconds.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `infra/local/` | new | Compose file, init script, setup script, emulator image, list of gaps |
| `shared/eventkit/` | new | The library, unit and integration tests |
| `services/adjudicator/` | modify | Uses eventkit for logs; Dockerfile and Compose get the extra build context |
| `compose.yaml`, `.gitignore` | modify | Include; ignore `.local/` |
| `tests/e2e/test_platform.py` | new | AC-2 to AC-5, AC-7 |
| `tests/repo/test_library.py` | new | AC-19 and ignored password file |

## Data Structures & Interfaces

```python
await add_event(connection, topic="...", key="...", event=Event.new("...", data))
await OutboxRelay(engine, settings).run(stop)


async def handle(event: Event) -> None: ...


await EventConsumer(engine, settings, group="...", topics=[...], handler=handle, dead_letter_topic="...").run(stop)

if not await first_time(connection, group, event):
    return  # inside the handler's own transaction
```

Ports on 127.0.0.1: PostgreSQL 5432, Kafka 9092, storage 4443, sign-in 9099, Kafka UI 8085.

## Techniques

- New runtime libraries: `sqlalchemy[asyncio]`, `asyncpg`, `pydantic`, `confluent-kafka`, `google-auth`; all already in
  `tech-stack.md` or required by it.
- The normal `Producer` is used, because the async one cannot send headers. Only `flush` blocks, so it runs in a thread.
- Integration tests use Testcontainers for PostgreSQL and Kafka, and short retry delays passed as settings.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-6 | Timed start; `down`, `down -v` | manual |
| AC-2 to AC-5, AC-7 | `tests/e2e/test_platform.py` | e2e |
| AC-8 | `infra/local/README.md` | review |
| AC-9 to AC-12 | `shared/eventkit/tests/integration/test_outbox.py` | integration |
| AC-13 to AC-16, AC-22 to AC-24 | `shared/eventkit/tests/integration/test_consumer.py`, `test_failures.py` | integration |
| AC-17, AC-21 | `shared/eventkit/tests/integration/test_flow.py` | integration |
| AC-18 | `shared/eventkit/tests/unit/test_settings.py` | unit |
| AC-19 | `tests/repo/test_library.py` | unit |
| AC-20 | `tests/e2e/test_skeleton.py`, image size | e2e, manual |

## Risks & Mitigations

- The emulator image is large (about 820 MB). It is used only for development.
- Google's Kafka sign-in cannot be proven locally. Its token format is unit-tested; feature 030 proves the connection.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I to IV | ✅ | Spec approved; tests with code; libraries from the approved list |
| V. Independent services | ✅ | eventkit has no business terms, checked by a test |
| VI. Events never lost | ✅ | The purpose of this feature |
| VII. AI reports, rules decide | — | Not touched |
| VIII. Local first | ✅ | No Google account |
| IX. Secure and fictional | ✅ | Ports on 127.0.0.1; passwords of people outside Git |
| X. Asynchronous Python | ✅ | Blocking calls in threads |
